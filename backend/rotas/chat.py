"""RF06 — chat do cidadão.

1. Se o n8n (WF01) estiver configurado e no ar, a mensagem vai para ele.
2. Se não estiver, o próprio backend responde (RAG + LangChain/OpenAI).
O cidadão nunca vê erro técnico: só uma mensagem amigável.
"""
import logging
import re

import httpx
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.auditoria import registrar
from backend.config import N8N_WEBHOOK_CHATBOT, OPENAI_MODEL
from backend.db import obter_sessao
from backend.modelos import Solicitacao, Usuario
from backend.permissoes import exigir_perfil

router = APIRouter(prefix="/chat", tags=["Chatbot"])
log = logging.getLogger("seplag")

INDISPONIVEL = ("A assistente está indisponível no momento. Tente novamente em alguns minutos "
                "ou abra uma solicitação em “Nova solicitação”.")
PROTOCOLO = re.compile(r"SEP-\d{4}-\d{4}", re.IGNORECASE)
PALAVRAS_PROTOCOLO = ("protocolo", "minha solicita", "meu pedido", "meu requerimento", "andamento")


class Mensagem(BaseModel):
    texto: str
    servico: str | None = None
    concurso: str | None = None
    sessao_id: str


def _recursos():
    from inteligencia_artificial import recursos
    return recursos.obter()


def recarregar():
    from inteligencia_artificial import recursos
    recursos.recarregar()


# ---------- ferramenta: consultar protocolo do próprio usuário ----------
def protocolos_do_usuario(sessao: Session, usuario: Usuario, texto: str) -> str:
    citados = {p.upper() for p in PROTOCOLO.findall(texto)}
    if not citados and not any(p in texto.lower() for p in PALAVRAS_PROTOCOLO):
        return ""
    consulta = sessao.query(Solicitacao).filter(Solicitacao.solicitante_id == usuario.id)
    if citados:
        consulta = consulta.filter(Solicitacao.protocolo.in_(citados))
    linhas = []
    for s in consulta.order_by(Solicitacao.criado_em.desc()).limit(5):
        linha = f"{s.protocolo} — serviço {s.categoria} — situação: {s.situacao}"
        if s.resposta_publica:  # só o que já foi aprovado
            linha += f" — resposta aprovada: {s.resposta_publica}"
        linhas.append(linha)
    if citados and not linhas:
        return "Nenhum protocolo com esse número pertence a este usuário."
    return "\n".join(linhas)


# ---------- rota ----------
def _via_n8n(msg: Mensagem, usuario: Usuario) -> dict | None:
    if not N8N_WEBHOOK_CHATBOT:
        return None
    payload = {"usuario_id": usuario.id, "sessao_id": f"{usuario.id}:{msg.sessao_id}",
               "mensagem": msg.texto, "servico": msg.servico, "concurso": msg.concurso}
    try:
        r = httpx.post(N8N_WEBHOOK_CHATBOT, json=payload, timeout=60)
        r.raise_for_status()
        dados = r.json()
        return {"resposta": dados.get("resposta") or dados.get("output") or str(dados),
                "fontes": dados.get("fontes", []), "modo": "n8n"}
    except (httpx.HTTPError, ValueError) as erro:
        log.info("n8n indisponível (%s); respondendo pelo backend.", erro)
        return None


@router.post("")
def conversar(msg: Mensagem, usuario: Usuario = Depends(exigir_perfil("CIDADAO")),
              sessao: Session = Depends(obter_sessao)):
    from inteligencia_artificial.agentes.coordenador import Agente

    resultado = _via_n8n(msg, usuario)
    if resultado is None:
        try:
            ctx = {"usuario_id": usuario.id,  # a aplicação fixa o usuário: o modelo não escolhe
                   "protocolos_texto": protocolos_do_usuario(sessao, usuario, msg.texto)}
            resultado = Agente(sessao, _recursos()).executar(
                {"tipo": "mensagem_chat", "texto": msg.texto, "servico": msg.servico}, ctx)
        except Exception as erro:  # noqa: BLE001
            log.exception("Erro no chatbot local: %s", erro)
            resultado = {"resposta": INDISPONIVEL, "fontes": [], "modo": "erro"}
    registrar(sessao, "CHAT", None, ferramenta=resultado["modo"],
              modelo=OPENAI_MODEL if resultado["modo"] in ("llm", "agente") else None, versao_prompt="v1",
              fontes=[f["documento"] for f in resultado["fontes"]],
              sucesso=resultado["modo"] != "erro")
    sessao.commit()
    return resultado
