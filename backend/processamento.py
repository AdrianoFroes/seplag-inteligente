"""RF03 + RF10 — processamento de uma solicitação, coordenado pelo agente (RF11).

O fluxo está em inteligencia_artificial/agentes/coordenador.py (_processar_solicitacao):
extrair_dados -> verificar_duplicidade -> validar_regras -> buscar_acervo -> redigir_minuta
-> encaminhar_revisao. Em falha: registrar_excecao (Erro de processamento, estado preservado).
Transições de estado e liberação de respostas são da aplicação, não do modelo.
"""
from backend.estados import Estado
from backend.modelos import Solicitacao

ABERTOS = [Estado.RECEBIDA.value, Estado.EM_PROCESSAMENTO.value, Estado.AGUARDANDO_REVISAO.value,
           Estado.AGUARDANDO_COMPLEMENTACAO.value, Estado.EM_CORRECAO.value, Estado.ERRO_PROCESSAMENTO.value]


def reunir_registros(sol: Solicitacao):
    # a complementação mais recente vem primeiro: corrige o que foi dito antes
    partes = sol.descricao.split("[Complementação do cidadão")
    textos = [(f"complementação {i}", "[" + t) for i, t in reversed(list(enumerate(partes[1:], 1)))]
    textos.append(("descrição", partes[0]))
    estruturados, erros = [], []
    for d in sol.documentos:
        if d.erro_leitura:
            erros.append(f"{d.nome_original}: {d.erro_leitura}")
        if d.texto_extraido:
            textos.append((d.nome_original, d.texto_extraido))
        dados = (d.dados_extraidos or {}).get("dados")
        if isinstance(dados, dict):
            estruturados.append((d.nome_original, dados))
        elif isinstance(dados, list) and dados and isinstance(dados[0], dict):
            estruturados.append((d.nome_original, dados[0]))
        for tabela in (d.dados_extraidos or {}).get("tabelas") or []:
            regs = tabela.get("registros") or []
            if regs and isinstance(regs[0], dict):
                estruturados.append((f"{d.nome_original} ({tabela.get('origem', 'tabela')})", regs[0]))
    return textos, estruturados, erros


def processar(sessao, sol: Solicitacao, recursos: dict, evento: str = "solicitacao_enviada") -> Solicitacao:
    """Espera a solicitação em 'Em processamento'. Termina em 'Aguardando revisão' ou 'Erro'."""
    from inteligencia_artificial.agentes.coordenador import Agente
    return Agente(sessao, recursos, sol.protocolo).executar({"tipo": evento}, {"solicitacao": sol})
