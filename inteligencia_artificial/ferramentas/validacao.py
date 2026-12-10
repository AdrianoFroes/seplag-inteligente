"""Ferramenta de validação (RF03): ausências, classificação divergente, erros de leitura e duplicidade.

Contrato: validar(categoria, extracao, erros_leitura, duplicados) -> (verificacoes, pendencias)
"""
from backend.config import SERVICOS
from backend.regras_negocio import PERGUNTAS, REGRAS


def validar(categoria: str, extracao: dict, erros_leitura: list[str], duplicados: list[str]):
    verificacoes, pendencias = [], []
    campos = extracao["campos"]
    for campo in REGRAS[categoria]["obrigatorios"]:
        if campo in campos:
            verificacoes.append({"descricao": f"Campo obrigatório '{campo}' encontrado "
                                              f"({campos[campo]['origem']})", "resultado": "ok"})
        else:
            verificacoes.append({"descricao": f"Campo obrigatório '{campo}' não informado", "resultado": "falha"})
            pendencias.append(PERGUNTAS[campo])

    sugerida = extracao.get("categoria_sugerida")
    if sugerida and sugerida != categoria:
        verificacoes.append({"descricao": f"O texto parece tratar de {sugerida} — {SERVICOS[sugerida]}, "
                                          f"mas foi registrado como {categoria}. Confira o serviço.",
                             "resultado": "falha"})
    elif sugerida == categoria:
        verificacoes.append({"descricao": "Serviço informado é coerente com o texto", "resultado": "ok"})
    else:
        verificacoes.append({"descricao": "Não foi possível classificar o texto automaticamente",
                             "resultado": "nao_verificado"})

    for erro in erros_leitura:
        verificacoes.append({"descricao": f"Falha de leitura: {erro}", "resultado": "falha"})
    for protocolo in duplicados:
        verificacoes.append({"descricao": f"Possível duplicidade: {protocolo} (mesmo serviço, em aberto)",
                             "resultado": "falha"})
    return verificacoes, pendencias
