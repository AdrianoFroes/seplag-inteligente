"""Fila e revisão humana das respostas individuais (RF10) — perfil ANALISTA.

Também expõe o endpoint que o agente/n8n usa para entregar o dicionário de resposta.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db import obter_sessao
from backend.estados import Estado, TransicaoInvalida
from backend.modelos import Solicitacao, Usuario
from backend.permissoes import exigir_perfil
from backend.schemas import DecisaoAnalista, DicionarioResposta
from backend.servicos import aplicar_decisao, mudar_estado

router = APIRouter(prefix="/analise", tags=["Análise individual"])
analista = exigir_perfil("ANALISTA")


@router.get("/fila")
def fila(usuario: Usuario = Depends(analista), sessao: Session = Depends(obter_sessao)):
    estados = [Estado.AGUARDANDO_REVISAO.value, Estado.EM_CORRECAO.value, Estado.REPROVADA.value,
               Estado.ERRO_PROCESSAMENTO.value, Estado.EM_PROCESSAMENTO.value]
    consulta = select(Solicitacao).where(Solicitacao.situacao.in_(estados)).order_by(Solicitacao.criado_em)
    return [{"protocolo": s.protocolo, "categoria": s.categoria, "situacao": s.situacao,
             "criado_em": s.criado_em} for s in sessao.scalars(consulta)]


@router.get("/{protocolo}")
def detalhe(protocolo: str, usuario: Usuario = Depends(analista),
            sessao: Session = Depends(obter_sessao)):
    sol = _buscar(sessao, protocolo)
    return {
        "protocolo": sol.protocolo, "categoria": sol.categoria, "descricao": sol.descricao,
        "situacao": sol.situacao, "dicionario": sol.dicionario,
        "documentos": [{"nome": d.nome_original, "formato": d.formato, "erro": d.erro_leitura,
                        "texto": (d.texto_extraido or "")[:3000]} for d in sol.documentos],
        "historico": [{"de": h.estado_anterior, "para": h.estado_novo, "decisao": h.decisao,
                       "justificativa": h.justificativa, "data": h.data} for h in sol.historico],
    }


@router.post("/{protocolo}/decisao")
def decidir(protocolo: str, dados: DecisaoAnalista, usuario: Usuario = Depends(analista),
            sessao: Session = Depends(obter_sessao)):
    sol = _buscar(sessao, protocolo)
    try:
        aplicar_decisao(sessao, sol, dados.decisao, usuario.id, dados.justificativa, dados.minuta_editada)
    except (TransicaoInvalida, ValueError) as erro:
        raise HTTPException(409, str(erro))
    sessao.commit()
    return {"protocolo": protocolo, "situacao": sol.situacao}


@router.post("/{protocolo}/reprocessar")
def reprocessar(protocolo: str, usuario: Usuario = Depends(analista),
                sessao: Session = Depends(obter_sessao)):
    """Nova tentativa após erro, reprovação ou pedido de correção (RF09/RF12). Mantém o histórico."""
    from backend.processamento import processar
    from inteligencia_artificial import recursos

    sol = _buscar(sessao, protocolo)
    try:
        if sol.situacao == Estado.REPROVADA.value:
            mudar_estado(sessao, sol, Estado.EM_CORRECAO, usuario.id)
        if sol.situacao != Estado.EM_PROCESSAMENTO.value:  # parado em processamento: só retoma (RF12)
            mudar_estado(sessao, sol, Estado.EM_PROCESSAMENTO, usuario.id)
    except TransicaoInvalida as erro:
        raise HTTPException(409, str(erro))
    sessao.commit()
    processar(sessao, sol, recursos.obter(), "reprocessamento_solicitado")
    return {"protocolo": protocolo, "situacao": sol.situacao}


# ---- usado pelo agente / workflow n8n (proteger com chave de serviço antes da entrega) ----
@router.post("/{protocolo}/dicionario", tags=["Agente"])
def receber_dicionario(protocolo: str, dicionario: DicionarioResposta,
                       sessao: Session = Depends(obter_sessao)):
    sol = _buscar(sessao, protocolo)
    destino = Estado.AGUARDANDO_REVISAO  # regra da equipe: o analista confirma qualquer pedido de complementação
    dicionario.situacao = destino
    sol.dicionario = dicionario.model_dump(mode="json")
    try:
        mudar_estado(sessao, sol, destino)
    except TransicaoInvalida as erro:
        raise HTTPException(409, str(erro))
    sessao.commit()
    return {"protocolo": protocolo, "situacao": sol.situacao}


def _buscar(sessao: Session, protocolo: str) -> Solicitacao:
    sol = sessao.scalar(select(Solicitacao).where(Solicitacao.protocolo == protocolo))
    if not sol:
        raise HTTPException(404, "Protocolo não encontrado")
    return sol
