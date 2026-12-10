"""Ferramenta de extração e classificação (RF03).

Regras determinísticas (expressões regulares): não inventa dado ausente e registra a origem
de cada campo (descrição ou nome do anexo). Contrato:
    extrair(textos: list[(origem, texto)], estruturados: list[(origem, dict)], categoria) -> dict
"""
import re
import unicodedata

from backend.regras_negocio import REGRAS

MESES = {"janeiro": 1, "fevereiro": 2, "marco": 3, "abril": 4, "maio": 5, "junho": 6, "julho": 7,
         "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12}
TIPOS_LICENCA = {"premio": "licença-prêmio", "saude": "tratamento da própria saúde",
                 "familia": "doença em pessoa da família", "qualificacao": "qualificação profissional",
                 "mandato": "mandato classista/eletivo", "politica": "atividade política", "ferias": "férias"}
CONSIGNATARIAS = ["banco pan", "bmg", "banco pine", "daycoval", "pix card", "meucashcard", "neo",
                  "taormina", "santander", "banco do brasil", "caixa", "bradesco", "itau", "sicredi", "sicoob"]


def sem_acento(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def _matricula(t):
    m = re.search(r"matricula\D{0,15}(\d[\d.\-]{3,14}\d)", t)
    return re.sub(r"\D", "", m.group(1)) if m else None


def _mes_referencia(t):
    m = re.search(r"\b(0?[1-9]|1[0-2])\s*/\s*(20\d{2})\b", t)
    if m:
        return f"{int(m.group(1)):02d}/{m.group(2)}"
    m = re.search(r"\b(" + "|".join(MESES) + r")\b(?:\s+de)?\s+(20\d{2})", t)
    return f"{MESES[m.group(1)]:02d}/{m.group(2)}" if m else None


def _ano_calendario(t):
    m = re.search(r"(?:ano[- ]calendario|exercicio|ano de|declaracao de|irpf)\D{0,10}(20\d{2})", t)
    if m:
        return m.group(1)
    anos = re.findall(r"\b(20[0-3]\d)\b", t)
    return anos[0] if len(set(anos)) == 1 else None  # só aceita se houver um único ano citado


def _tipo_licenca(t):
    for chave, nome in TIPOS_LICENCA.items():
        if chave in t:
            return nome
    return None


def _consignataria(t):
    return next((c.title() for c in CONSIGNATARIAS if re.search(rf"\b{c}\b", t)), None)


def _numero_processo(t):
    m = re.search(r"\b(SEP-\d{4}-\d{4})\b", t, re.IGNORECASE)
    if m:
        return m.group(1).upper()
    m = re.search(r"(?:processo|protocolo|sigadoc)\D{0,12}([A-Za-z]{0,6}[\d][\d./\-A-Za-z]{4,30}\d)", t)
    return m.group(1) if m else None


def _concurso(t):
    m = re.search(r"(?:concurso|edital|processo seletivo|seletivo)\s+(?:n[ºo°.]?\s*)?(?:de |da |do |para |sies )?"
                  r"([\w./\-ºª ]{3,60}?)(?:[.,;:!?\n]|$)", t)
    return m.group(1).strip() if m else None


EXTRATORES = {"matricula": _matricula, "mes_referencia": _mes_referencia, "ano_calendario": _ano_calendario,
              "tipo_licenca": _tipo_licenca, "consignataria": _consignataria,
              "numero_processo": _numero_processo, "concurso": _concurso}
SINONIMOS = {"matricula": "matricula", "matricula_funcional": "matricula", "mes": "mes_referencia",
             "competencia": "mes_referencia", "ano": "ano_calendario", "processo": "numero_processo",
             "protocolo": "numero_processo", "edital": "concurso", "banco": "consignataria"}


def classificar(texto: str) -> tuple[str | None, dict]:
    """Sugere o serviço pelas palavras do texto. Devolve (código ou None, pontuação)."""
    t = sem_acento(texto)
    pontos = {cod: sum(t.count(sem_acento(p)) for p in r["palavras"]) for cod, r in REGRAS.items()}
    melhor = max(pontos, key=pontos.get)
    return (melhor if pontos[melhor] > 0 else None), {k: v for k, v in pontos.items() if v}


def extrair(textos: list[tuple[str, str]], estruturados: list[tuple[str, dict]] | None = None,
            categoria: str | None = None, concurso_informado: str | None = None) -> dict:
    campos: dict[str, dict] = {}
    if concurso_informado:
        campos["concurso"] = {"valor": concurso_informado.strip(), "origem": "formulário"}
    # 1) dados estruturados (JSON/CSV/XLSX) têm prioridade: vieram em campos nomeados
    for origem, dados in estruturados or []:
        for chave, valor in (dados or {}).items():
            nome = SINONIMOS.get(sem_acento(str(chave)).replace(" ", "_"), sem_acento(str(chave)).replace(" ", "_"))
            if nome in EXTRATORES and valor not in (None, "") and nome not in campos:
                campos[nome] = {"valor": str(valor).strip(), "origem": origem}
    # 2) texto livre (descrição, PDF, DOCX, transcrição do áudio, OCR)
    for origem, texto in textos:
        t = sem_acento(texto or "")
        for nome, funcao in EXTRATORES.items():
            if nome not in campos and (valor := funcao(t)):
                campos[nome] = {"valor": valor, "origem": origem}
    sugerida, pontos = classificar(" ".join(t for _, t in textos))
    return {"campos": campos, "categoria_sugerida": sugerida, "pontuacao_classificacao": pontos}
