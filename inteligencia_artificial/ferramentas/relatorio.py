"""Ferramentas do relatório gerencial (RF08): redigir a minuta e conferir os números.

O modelo recebe apenas números agregados (nenhum dado pessoal). Sem modelo, um texto padrão é
montado por código a partir dos mesmos indicadores.
"""
import json
import re

from backend.config import SERVICOS
from inteligencia_artificial.prompts.relatorio import SISTEMA, USUARIO, VERSAO

SITUACOES = {"recebida": "recebida", "em_processamento": "em processamento",
             "aguardando_revisao": "aguardando revisão", "aprovada": "aprovada", "respondida": "respondida",
             "aguardando_complementacao": "aguardando complementação",
             "erro_processamento": "erro de processamento", "reprovada": "reprovada", "em_correcao": "em correção"}


def _fmt(n) -> str:
    return str(n).replace(".", ",")


def _descrever_filtros(f: dict) -> str:
    partes = [f"de {f.get('inicio') or 'início'} a {f.get('fim') or 'hoje'}"]
    if f.get("categorias"):
        partes.append("serviços: " + ", ".join(f["categorias"]))
    if f.get("situacoes"):
        partes.append("situações: " + ", ".join(f["situacoes"]))
    return "; ".join(partes)


def texto_padrao(ind: dict, filtros: dict) -> str:
    """Minuta montada por código (sem modelo de linguagem)."""
    k, t = ind["kpis"], ind["tabelas"]
    total = k["total"]
    linhas = ["## Resumo",
              f"No período ({_descrever_filtros(filtros)}) foram registradas {total} solicitações, "
              f"das quais {k['respondidas']} foram respondidas ({_fmt(k['taxa_resposta_pct'])}%)."]
    linhas.append("\n## Volume e distribuição por serviço")
    for r in t["por_servico"][:3]:
        linhas.append(f"- {r['servico']}: {r['solicitacoes']} ({_fmt(r['percentual'])}%)")
    linhas.append("\n## Situação dos atendimentos e pendências")
    for r in t["por_situacao"]:
        linhas.append(f"- {SITUACOES.get(r['situacao'], r['situacao']).capitalize()}: "
                      f"{r['solicitacoes']} ({_fmt(r['percentual'])}%)")
    linhas.append(f"Aguardando complementação do cidadão: {k['pendentes_cidadao']}. "
                  f"Em andamento: {k['em_andamento']}.")
    linhas.append("\n## Tempo de atendimento")
    if k["tempo_medio_dias"] is None:
        linhas.append("Ainda não há solicitações respondidas no período; o tempo médio não pode ser calculado.")
    else:
        linhas.append(f"Tempo médio do registro até a resposta: {_fmt(k['tempo_medio_dias'])} dias.")
    linhas.append("\n## Tendências observáveis")
    meses = t["evolucao_mensal"]
    if len(meses) >= 2:
        a, b = meses[-2], meses[-1]
        sentido = "aumento" if b["registradas"] > a["registradas"] else \
            "redução" if b["registradas"] < a["registradas"] else "estabilidade"
        linhas.append(f"Registradas: {a['registradas']} em {a['mes']} e {b['registradas']} em {b['mes']} ({sentido}). "
                      "Os dados não permitem atribuir causas a essa variação.")
    else:
        linhas.append("Há menos de dois meses de dados; não é possível apontar tendência.")
    linhas.append("\n## Limitações")
    linhas.append("Dados fictícios de teste do protótipo. O mês corrente pode estar incompleto. "
                  "Solicitações não respondidas não entram no tempo médio.")
    return "\n".join(linhas)


def redigir(ind: dict, filtros: dict, versao_dados: str, orientacao: str | None, llm=None) -> tuple[str, str | None]:
    if llm is None:
        return texto_padrao(ind, filtros), None
    compacto = {"kpis": ind["kpis"], "tabelas": ind["tabelas"]}
    mensagens = [("system", SISTEMA),
                 ("human", USUARIO.format(filtros=_descrever_filtros(filtros), versao_dados=versao_dados,
                                          indicadores=json.dumps(compacto, ensure_ascii=False, default=str),
                                          notas=ind.get("notas", ""), orientacao=orientacao or "nenhuma"))]
    saida = llm.invoke(mensagens)
    return getattr(saida, "content", str(saida)).strip(), f"{getattr(llm, 'model_name', 'llm')} / {VERSAO}"


NUMERO = re.compile(r"(?<![\w-])\d+(?:[.,]\d+)?(?![\w-])")


def _numeros_validos(ind: dict, filtros: dict) -> set[str]:
    validos: set[str] = set()

    def add(v):
        if isinstance(v, bool) or v is None:
            return
        if isinstance(v, float) and v != v:  # NaN
            return
        if isinstance(v, (int, float)):
            for x in {v, round(v, 1), round(v), int(v) if float(v).is_integer() else v}:
                s = f"{x}"
                validos.update({s, s.replace(".", ","), s.removesuffix(".0"), s.replace(".", ",").removesuffix(",0")})
        elif isinstance(v, str):
            validos.update(re.findall(r"\d+", v))
            validos.update(str(int(x)) for x in re.findall(r"\d+", v))

    def percorrer(o):
        if isinstance(o, dict):
            for v in o.values():
                percorrer(v)
        elif isinstance(o, list):
            validos.add(str(len(o)))
            for v in o:
                percorrer(v)
        else:
            add(o)

    percorrer(ind["kpis"]), percorrer(ind["tabelas"]), percorrer(filtros)
    validos.update({str(n) for n in range(0, 13)})  # contagens pequenas e meses do ano
    validos.update(re.findall(r"\d+", " ".join(SERVICOS)))  # SEP01..SEP10
    return validos


def conferir_numeros(texto: str, ind: dict, filtros: dict) -> list[str]:
    """Números citados no texto que NÃO existem nos indicadores (possível invenção do modelo)."""
    validos = _numeros_validos(ind, filtros)
    return sorted({n for n in NUMERO.findall(texto) if n not in validos and n.rstrip("0").rstrip(",.") not in validos})
