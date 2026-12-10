"""RF01 — registro, anexos, complementação e acompanhamento (perfil CIDADÃO)."""
import shutil
import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.auditoria import registrar
from backend.config import PASTA_ARMAZENAMENTO, TAMANHO_MAXIMO_MB
from backend.db import obter_sessao
from backend.estados import Estado
from backend.modelos import Documento, Solicitacao, Usuario
from backend.permissoes import exigir_perfil
from backend.schemas import Complementacao, SolicitacaoCriar, SolicitacaoSaida
from backend.servicos import gerar_protocolo, mudar_estado
from processamento.leitores import hash_arquivo, ler_arquivo

router = APIRouter(prefix="/solicitacoes", tags=["Solicitações"])
cidadao = exigir_perfil("CIDADAO")


@router.post("", response_model=SolicitacaoSaida)
def criar(dados: SolicitacaoCriar, usuario: Usuario = Depends(cidadao),
          sessao: Session = Depends(obter_sessao)):
    sol = Solicitacao(protocolo=gerar_protocolo(sessao), solicitante_id=usuario.id,
                      categoria=dados.categoria, concurso=dados.concurso, descricao=dados.descricao)
    sessao.add(sol)
    sessao.flush()
    registrar(sessao, "solicitacao_recebida", sol.protocolo)
    sessao.commit()
    sessao.refresh(sol)
    return sol


@router.get("/minhas", response_model=list[SolicitacaoSaida])
def minhas(usuario: Usuario = Depends(cidadao), sessao: Session = Depends(obter_sessao)):
    consulta = select(Solicitacao).where(Solicitacao.solicitante_id == usuario.id) \
        .order_by(Solicitacao.criado_em.desc())
    return sessao.scalars(consulta).all()


def _da_pessoa(sessao: Session, protocolo: str, usuario: Usuario) -> Solicitacao:
    sol = sessao.scalar(select(Solicitacao).where(Solicitacao.protocolo == protocolo))
    if not sol or sol.solicitante_id != usuario.id:  # isolamento entre usuários (RF04)
        raise HTTPException(404, "Protocolo não encontrado")
    return sol


@router.get("/{protocolo}", response_model=SolicitacaoSaida)
def consultar(protocolo: str, usuario: Usuario = Depends(cidadao),
              sessao: Session = Depends(obter_sessao)):
    return _da_pessoa(sessao, protocolo, usuario)


DESCRICAO_POR_ANEXO = "Solicitação enviada por anexo"


@router.post("/{protocolo}/anexos")
def anexar(protocolo: str, arquivo: UploadFile = File(...), usuario: Usuario = Depends(cidadao),
           sessao: Session = Depends(obter_sessao)):
    sol = _da_pessoa(sessao, protocolo, usuario)
    if sol.situacao not in (Estado.RECEBIDA.value, Estado.AGUARDANDO_COMPLEMENTACAO.value):
        raise HTTPException(409, "Anexos só podem ser enviados no registro ou na complementação")

    pasta = PASTA_ARMAZENAMENTO / protocolo
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"{uuid.uuid4().hex[:8]}_{arquivo.filename}"
    with destino.open("wb") as saida:  # original preservado (RF02)
        shutil.copyfileobj(arquivo.file, saida)

    leitura = ler_arquivo(destino, TAMANHO_MAXIMO_MB)
    doc = Documento(solicitacao_id=sol.id, nome_original=arquivo.filename, caminho=str(destino),
                    formato=leitura.formato, tamanho_bytes=destino.stat().st_size,
                    hash_sha256=hash_arquivo(destino), texto_extraido=leitura.texto or None,
                    dados_extraidos={"tabelas": leitura.tabelas, "dados": leitura.dados,
                                     "origem": leitura.origem},
                    erro_leitura=leitura.erro)
    sessao.add(doc)
    # Pedido feito só por áudio: a transcrição passa a ser a descrição (o áudio original fica guardado)
    if leitura.formato == "audio" and leitura.texto and sol.descricao.startswith(DESCRICAO_POR_ANEXO):
        sol.descricao = f"{leitura.texto}\n\n(Transcrição automática do áudio {arquivo.filename})"
    registrar(sessao, "anexo_recebido", protocolo, ferramenta=f"leitor_{leitura.formato}",
              sucesso=leitura.erro is None, erro=leitura.erro)
    sessao.commit()
    return {"arquivo": arquivo.filename, "formato": leitura.formato, "erro_leitura": leitura.erro,
            "transcricao": leitura.texto if leitura.formato == "audio" else None}


@router.post("/{protocolo}/enviar")
def enviar_para_processamento(protocolo: str, usuario: Usuario = Depends(cidadao),
                              sessao: Session = Depends(obter_sessao)):
    """Fecha o registro (ou a complementação), processa e encaminha à revisão humana."""
    sol = _da_pessoa(sessao, protocolo, usuario)
    if sol.situacao not in (Estado.RECEBIDA.value, Estado.AGUARDANDO_COMPLEMENTACAO.value):
        raise HTTPException(409, "Esta solicitação já foi enviada.")  # evita processar duas vezes
    evento = ("complementacao_enviada" if sol.situacao == Estado.AGUARDANDO_COMPLEMENTACAO.value
              else "solicitacao_enviada")
    mudar_estado(sessao, sol, Estado.EM_PROCESSAMENTO, usuario.id)
    sessao.commit()
    from backend.processamento import processar
    from inteligencia_artificial import recursos
    processar(sessao, sol, recursos.obter(), evento)
    return {"protocolo": protocolo, "situacao": sol.situacao}


@router.post("/{protocolo}/complementacao")
def complementar(protocolo: str, dados: Complementacao, usuario: Usuario = Depends(cidadao),
                 sessao: Session = Depends(obter_sessao)):
    """RF01 — o cidadão responde às pendências (texto). Anexos vão por /anexos; depois, /enviar."""
    sol = _da_pessoa(sessao, protocolo, usuario)
    if sol.situacao != Estado.AGUARDANDO_COMPLEMENTACAO.value:
        raise HTTPException(409, "Esta solicitação não está aguardando complementação.")
    sol.descricao = f"{sol.descricao}\n\n[Complementação do cidadão em {datetime.now():%d.%m.%Y %H:%M}]\n{dados.texto.strip()}"
    registrar(sessao, "complementacao_recebida", protocolo)
    sessao.commit()
    return {"protocolo": protocolo, "situacao": sol.situacao}


@router.get("/{protocolo}/pendencias")
def pendencias(protocolo: str, usuario: Usuario = Depends(cidadao), sessao: Session = Depends(obter_sessao)):
    """O que o analista pediu ao cidadão: só os campos autorizados (versão pública)."""
    sol = _da_pessoa(sessao, protocolo, usuario)
    if sol.situacao != Estado.AGUARDANDO_COMPLEMENTACAO.value:
        return {"pendencias": [], "mensagem": None}
    ultimo = sol.historico[-1] if sol.historico else None
    lista = (sol.dicionario or {}).get("pendencias", [])
    return {"pendencias": lista, "mensagem": ultimo.justificativa if ultimo else None}
