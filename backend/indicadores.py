"""Indicadores do dashboard gerencial (RF07). Calculados por código, nunca pelo modelo de linguagem.

Regras (documentadas para o relatório técnico):
- Universo: solicitações com `criado_em` dentro do período filtrado; filtros de categoria e
  situação (atual) aplicados sobre esse universo. Cada solicitação conta uma vez (chave: protocolo).
- Percentuais: denominador = total de solicitações do universo filtrado.
- Decisões humanas: contadas a partir do HISTÓRICO (cada decisão registrada é um evento; uma
  solicitação corrigida e depois aprovada soma uma correção e uma aprovação).
- Tempo de atendimento: do registro (`criado_em`) até a primeira entrada em `respondida`.
  Solicitações não respondidas ficam fora da média (contadas à parte como "em aberto").
- Dados ausentes: data de resposta ausente = não respondida; nunca é preenchida por estimativa.
"""
from datetime import date

import pandas as pd
from sqlalchemy.orm import Session

from backend.config import SERVICOS
from backend.modelos import HistoricoEstado, Solicitacao

PENDENTES = {"aguardando_complementacao"}
EM_ANDAMENTO = {"recebida", "em_processamento", "aguardando_revisao", "em_correcao", "erro_processamento"}
ROTULO_DECISAO = {"aprovar": "Aprovações", "reprovar": "Reprovações",
                  "solicitar_correcao": "Correções", "solicitar_complementacao": "Complementações"}


def _carregar(sessao: Session) -> tuple[pd.DataFrame, pd.DataFrame]:
    sol = pd.read_sql(sessao.query(Solicitacao.id, Solicitacao.protocolo, Solicitacao.categoria,
                                   Solicitacao.concurso, Solicitacao.situacao,
                                   Solicitacao.criado_em).statement, sessao.bind)
    hist = pd.read_sql(sessao.query(HistoricoEstado.solicitacao_id, HistoricoEstado.estado_novo,
                                    HistoricoEstado.decisao, HistoricoEstado.data).statement, sessao.bind)
    sol["criado_em"] = pd.to_datetime(sol["criado_em"])
    hist["data"] = pd.to_datetime(hist["data"])
    return sol.drop_duplicates("protocolo"), hist


def calcular(sessao: Session, inicio: date | None = None, fim: date | None = None,
             categorias: list[str] | None = None, situacoes: list[str] | None = None) -> dict:
    sol, hist = _carregar(sessao)
    if inicio:
        sol = sol[sol["criado_em"] >= pd.Timestamp(inicio)]
    if fim:
        sol = sol[sol["criado_em"] < pd.Timestamp(fim) + pd.Timedelta(days=1)]
    if categorias:
        sol = sol[sol["categoria"].isin(categorias)]
    if situacoes:
        sol = sol[sol["situacao"].isin(situacoes)]
    hist = hist[hist["solicitacao_id"].isin(sol["id"])]
    total = len(sol)
    sol = sol.assign(servico=sol["categoria"].map(lambda c: SERVICOS.get(c, c)))

    def pct(n):
        return round(100 * n / total, 1) if total else 0.0

    # 1. Solicitações por serviço
    t1 = sol.groupby("servico").size().rename("solicitacoes").reset_index()
    t1["percentual"] = t1["solicitacoes"].map(pct)
    t1 = t1.sort_values("solicitacoes", ascending=False)

    # 2. Solicitações por situação
    t2 = sol.groupby("situacao").size().rename("solicitacoes").reset_index()
    t2["percentual"] = t2["solicitacoes"].map(pct)
    t2 = t2.sort_values("solicitacoes", ascending=False)

    # 3. Evolução mensal: registradas x respondidas no mês
    resp = hist[hist["estado_novo"] == "respondida"].groupby("solicitacao_id")["data"].min()
    # dict + to_datetime: funciona também quando ainda não há nenhuma resposta (série vazia)
    sol = sol.assign(respondida_em=pd.to_datetime(sol["id"].map(resp.to_dict())))
    reg = sol.groupby(sol["criado_em"].dt.to_period("M")).size().rename("registradas")
    rsp = sol.dropna(subset=["respondida_em"]).groupby(
        sol["respondida_em"].dropna().dt.to_period("M")).size().rename("respondidas")
    t3 = pd.concat([reg, rsp], axis=1).fillna(0).astype(int).sort_index().reset_index(names="mes")
    t3["mes"] = t3["mes"].astype(str)

    # 4. Decisões humanas por serviço (histórico)
    dec = hist.dropna(subset=["decisao"]).merge(sol[["id", "servico"]], left_on="solicitacao_id", right_on="id")
    t4 = (dec.assign(decisao=dec["decisao"].map(ROTULO_DECISAO))
          .pivot_table(index="servico", columns="decisao", values="id", aggfunc="count", fill_value=0)
          .reset_index())
    for col in ROTULO_DECISAO.values():
        if col not in t4:
            t4[col] = 0
    t4 = t4[["servico", *ROTULO_DECISAO.values()]]

    # 5. Tempo de atendimento por serviço (dias)
    concluidas = sol.dropna(subset=["respondida_em"])
    dias = (concluidas["respondida_em"] - concluidas["criado_em"]).dt.total_seconds() / 86400
    t5 = (concluidas.assign(dias=dias).groupby("servico")["dias"]
          .agg(respondidas="count", media_dias="mean", mediana_dias="median").round(1).reset_index())
    abertas = sol[sol["respondida_em"].isna()].groupby("servico").size().rename("em_aberto")
    t5 = t5.merge(abertas, on="servico", how="outer").fillna({"respondidas": 0, "em_aberto": 0})
    t5[["respondidas", "em_aberto"]] = t5[["respondidas", "em_aberto"]].astype(int)

    # Indicadores-resumo (inclui indicadores específicos do domínio)
    respondidas = int((sol["situacao"] == "respondida").sum())
    teve_complementacao = hist[hist["estado_novo"] == "aguardando_complementacao"]["solicitacao_id"].nunique()
    kpis = {
        "total": total,
        "respondidas": respondidas,
        "pendentes_cidadao": int(sol["situacao"].isin(PENDENTES).sum()),
        "em_andamento": int(sol["situacao"].isin(EM_ANDAMENTO).sum()),
        "reprovadas": int((sol["situacao"] == "reprovada").sum()),
        "tempo_medio_dias": round(float(dias.mean()), 1) if len(dias) else None,
        "taxa_resposta_pct": pct(respondidas),
        # domínio SEPLAG: quanto do atendimento exige que o cidadão complemente documentos
        "taxa_complementacao_pct": pct(teve_complementacao),
    }

    def registros(df):
        # NaN (ex.: média de um serviço sem respostas) vira None: JSON válido e "sem dado", não zero
        return df.astype(object).where(pd.notna(df), None).to_dict(orient="records")

    return {
        "filtros": {"inicio": str(inicio) if inicio else None, "fim": str(fim) if fim else None,
                    "categorias": categorias, "situacoes": situacoes},
        "kpis": kpis,
        "tabelas": {
            "por_servico": registros(t1),
            "por_situacao": registros(t2),
            "evolucao_mensal": registros(t3),
            "decisoes_por_servico": registros(t4),
            "tempo_por_servico": registros(t5),
        },
        "notas": __doc__.split("Regras (documentadas para o relatório técnico):")[1].strip(),
    }
