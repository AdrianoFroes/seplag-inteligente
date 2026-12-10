"""Regras centrais: protocolo, mudança de estado e decisão humana."""
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.auditoria import registrar
from backend.estados import DECISAO_PARA_ESTADO, Estado, validar_transicao
from backend.modelos import HistoricoEstado, Solicitacao
from backend.schemas import DicionarioResposta, Revisao


def gerar_protocolo(sessao: Session) -> str:
    """Formato SEP-AAAA-NNNN, sequencial por ano."""
    ano = datetime.now().year
    prefixo = f"SEP-{ano}-"
    # usa o MAIOR número já emitido (não a contagem): continua certo mesmo após apagar registros
    ultimo = sessao.scalar(
        select(func.max(Solicitacao.protocolo)).where(Solicitacao.protocolo.like(prefixo + "%"))
    )
    numero = int(ultimo.rsplit("-", 1)[1]) if ultimo else 0
    return f"{prefixo}{numero + 1:04d}"


def mudar_estado(sessao: Session, solicitacao: Solicitacao, novo: Estado,
                 responsavel_id: int | None = None, decisao: str | None = None,
                 justificativa: str | None = None) -> None:
    atual = Estado(solicitacao.situacao)
    validar_transicao(atual, novo)
    versao = (solicitacao.dicionario or {}).get("versao")
    sessao.add(HistoricoEstado(
        solicitacao_id=solicitacao.id, estado_anterior=atual.value, estado_novo=novo.value,
        responsavel_id=responsavel_id, decisao=decisao, justificativa=justificativa,
        versao_dicionario=versao,
    ))
    solicitacao.situacao = novo.value
    registrar(sessao, f"estado:{atual.value}->{novo.value}", solicitacao.protocolo)


def aplicar_decisao(sessao: Session, solicitacao: Solicitacao, decisao: str, analista_id: int,
                    justificativa: str | None, minuta_editada: str | None) -> None:
    """Revisão humana da resposta individual (RF10). Só o aprovado vira resposta pública."""
    if not solicitacao.dicionario:
        raise ValueError("Solicitação sem dicionário de resposta para revisar.")
    dic = DicionarioResposta(**solicitacao.dicionario)

    if minuta_editada and minuta_editada != dic.minuta_resposta:
        dic.minuta_resposta = minuta_editada
        dic.versao += 1  # alteração gera nova versão

    novo_estado = DECISAO_PARA_ESTADO[decisao]
    dic.revisao = Revisao(decisao=decisao, responsavel_id=analista_id, data=datetime.now(),
                          versao_aprovada=dic.versao if decisao == "aprovar" else None,
                          justificativa=justificativa)
    dic.situacao = novo_estado
    solicitacao.dicionario = dic.model_dump(mode="json")
    mudar_estado(sessao, solicitacao, novo_estado, analista_id, decisao, justificativa)

    if decisao == "aprovar":
        solicitacao.resposta_publica = dic.minuta_resposta
        mudar_estado(sessao, solicitacao, Estado.RESPONDIDA, analista_id)
