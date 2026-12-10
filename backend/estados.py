"""Controle de estados da solicitação (contrato da página 8 dos requisitos gerais).

As transições são decididas pelo código, nunca pelo modelo de linguagem (RF11).
"""
from enum import Enum


class Estado(str, Enum):
    RECEBIDA = "recebida"
    EM_PROCESSAMENTO = "em_processamento"
    AGUARDANDO_REVISAO = "aguardando_revisao"
    APROVADA = "aprovada"
    RESPONDIDA = "respondida"
    AGUARDANDO_COMPLEMENTACAO = "aguardando_complementacao"
    ERRO_PROCESSAMENTO = "erro_processamento"
    REPROVADA = "reprovada"
    EM_CORRECAO = "em_correcao"


TRANSICOES: dict[Estado, set[Estado]] = {
    Estado.RECEBIDA: {Estado.EM_PROCESSAMENTO},
    Estado.EM_PROCESSAMENTO: {
        Estado.AGUARDANDO_REVISAO,
        Estado.AGUARDANDO_COMPLEMENTACAO,
        Estado.ERRO_PROCESSAMENTO,
    },
    Estado.AGUARDANDO_REVISAO: {
        Estado.APROVADA,
        Estado.REPROVADA,
        Estado.EM_CORRECAO,
        Estado.AGUARDANDO_COMPLEMENTACAO,
    },
    Estado.APROVADA: {Estado.RESPONDIDA},
    Estado.RESPONDIDA: set(),
    Estado.AGUARDANDO_COMPLEMENTACAO: {Estado.EM_PROCESSAMENTO},
    Estado.ERRO_PROCESSAMENTO: {Estado.EM_PROCESSAMENTO},
    Estado.REPROVADA: {Estado.EM_CORRECAO},
    Estado.EM_CORRECAO: {Estado.EM_PROCESSAMENTO},
}


class TransicaoInvalida(Exception):
    pass


def validar_transicao(atual: Estado, novo: Estado) -> None:
    """Levanta TransicaoInvalida se a mudança não estiver prevista no contrato."""
    if novo not in TRANSICOES[atual]:
        raise TransicaoInvalida(f"Transição não permitida: {atual.value} -> {novo.value}")


# Decisões do analista (RF10) e o estado resultante
DECISAO_PARA_ESTADO = {
    "aprovar": Estado.APROVADA,
    "reprovar": Estado.REPROVADA,
    "solicitar_correcao": Estado.EM_CORRECAO,
    "solicitar_complementacao": Estado.AGUARDANDO_COMPLEMENTACAO,
}

# Justificativa: opcional ao aprovar, obrigatória nas demais (regra da equipe)
DECISOES_COM_JUSTIFICATIVA = {"reprovar", "solicitar_correcao", "solicitar_complementacao"}
