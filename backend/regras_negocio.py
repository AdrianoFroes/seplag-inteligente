"""Regras de negócio da SEPLAG-MT (parte ESPECÍFICA do domínio, separada do código comum).

Para cada serviço: campos obrigatórios para analisar o pedido e palavras que ajudam a
classificar o texto. Fonte: Cartas de Serviço do Portal MT e páginas da SEPLAG (acervo).
Regra da equipe: a IA nunca decide; pendências viram sugestão de complementação para o analista.
"""

# campo -> pergunta mostrada ao cidadão quando o dado não for encontrado
PERGUNTAS = {
    "matricula": "Informe sua matrícula funcional.",
    "concurso": "Informe o concurso ou edital (nome e ano).",
    "mes_referencia": "Informe o mês e o ano de referência (ex.: 03/2026).",
    "ano_calendario": "Informe o ano-calendário (ex.: 2025).",
    "tipo_licenca": "Informe o tipo de licença (prêmio, saúde, família, qualificação etc.).",
    "consignataria": "Informe a instituição (banco ou consignatária) envolvida.",
    "numero_processo": "Informe o número do processo ou do protocolo que deseja acompanhar.",
}

REGRAS = {
    "SEP01": {"obrigatorios": ["concurso"],
              "palavras": ["concurso", "edital", "seletivo", "nomeação", "nomeacao", "classificação", "sies"]},
    "SEP02": {"obrigatorios": ["concurso"],
              "palavras": ["posse", "nomeado", "nomeada", "empossado", "tomar posse"]},
    "SEP03": {"obrigatorios": ["matricula", "mes_referencia"],
              "palavras": ["remuneração", "remuneracao", "salário", "salario", "ficha financeira", "pagamento"]},
    "SEP04": {"obrigatorios": ["matricula", "mes_referencia"],
              "palavras": ["holerite", "contracheque", "contra-cheque"]},
    "SEP05": {"obrigatorios": ["matricula", "ano_calendario"],
              "palavras": ["cédula c", "cedula c", "rendimentos", "imposto de renda", "irpf", "informe"]},
    "SEP06": {"obrigatorios": ["matricula"],
              "palavras": ["progressão", "progressao", "classe", "nível", "nivel", "enquadramento"]},
    "SEP07": {"obrigatorios": ["matricula", "tipo_licenca"],
              "palavras": ["licença", "licenca", "férias", "ferias", "afastamento", "prêmio", "premio"]},
    "SEP08": {"obrigatorios": ["matricula"],
              "palavras": ["consignado", "consignação", "consignacao", "margem", "empréstimo", "emprestimo", "desconto"]},
    "SEP09": {"obrigatorios": ["matricula"],
              "palavras": ["recadastramento", "atualização cadastral", "atualizacao cadastral", "cadastro"]},
    "SEP10": {"obrigatorios": ["numero_processo"],
              "palavras": ["andamento", "processo", "requerimento", "sigadoc", "tramitação", "tramitacao"]},
}

DIAS_DUPLICIDADE = 30  # mesmo cidadão + mesmo serviço em aberto nesse período = possível duplicidade
