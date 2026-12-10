"""RF07 — 5 gráficos + 5 tabelas com filtros por período, categoria e situação.
Todos os números vêm do endpoint /gestao/indicadores (SQL + Pandas no backend)."""
from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

import api

AZUL, VERDE, ROXO, LARANJA, VERMELHO, CINZA = "#0048B6", "#07866D", "#152E75", "#E6A447", "#C0392B", "#8A8F98"
SITUACOES = {
    "recebida": "Recebida", "em_processamento": "Em processamento",
    "aguardando_revisao": "Aguardando revisão", "aprovada": "Aprovada", "respondida": "Respondida",
    "aguardando_complementacao": "Aguardando complementação",
    "erro_processamento": "Erro de processamento", "reprovada": "Reprovada", "em_correcao": "Em correção",
}
COR_SITUACAO = {"Respondida": VERDE, "Aprovada": VERDE, "Aguardando complementação": LARANJA,
                "Aguardando revisão": ROXO, "Em processamento": AZUL, "Recebida": AZUL,
                "Em correção": ROXO, "Reprovada": VERMELHO, "Erro de processamento": CINZA}


def _filtros():
    servicos = api.get("/servicos")
    c1, c2, c3, c4 = st.columns([1, 1, 2, 2])
    inicio = c1.date_input("De", date(2026, 7, 1), format="DD/MM/YYYY")
    fim = c2.date_input("Até", date.today(), format="DD/MM/YYYY")
    cats = c3.multiselect("Serviço", list(servicos), format_func=lambda c: servicos[c], placeholder="Todos")
    sits = c4.multiselect("Situação", list(SITUACOES), format_func=SITUACOES.get, placeholder="Todas")
    params = [("inicio", inicio.isoformat()), ("fim", fim.isoformat())]
    params += [("categoria", c) for c in cats] + [("situacao", s) for s in sits]
    return "&".join(f"{k}={v}" for k, v in params)


def _kpis(k: dict):
    cols = st.columns(6)
    cols[0].metric("Solicitações", k["total"])
    cols[1].metric("Respondidas", k["respondidas"], f"{k['taxa_resposta_pct']}%", delta_color="off")
    cols[2].metric("Pendências", k["pendentes_cidadao"])
    cols[3].metric("Em andamento", k["em_andamento"])
    cols[4].metric("Tempo médio (dias)", k["tempo_medio_dias"] if k["tempo_medio_dias"] else "—")
    cols[5].metric("Complementação", f"{k['taxa_complementacao_pct']}%")


def _layout(fig, altura=320):
    fig.update_layout(height=altura, margin=dict(l=10, r=10, t=10, b=10),
                      legend=dict(orientation="h", y=-0.2), plot_bgcolor="white", paper_bgcolor="white",
                      font=dict(family="Nunito Sans, sans-serif", color="#272727"))
    return fig


def mostrar():
    st.markdown("### Dashboard gerencial")
    st.caption("Dados de teste do protótipo (fictícios) · indicadores calculados no backend (SQL + Pandas)")
    consulta = _filtros()
    try:
        d = api.get(f"/gestao/indicadores?{consulta}")
    except Exception as erro:  # noqa: BLE001
        st.error(erro)
        return
    desenhar(d)


def desenhar(d: dict, mostrar_notas: bool = True):
    """Desenha KPIs, 5 gráficos e 5 tabelas a partir de um resultado de indicadores.
    Usado pelo dashboard e pela revisão do relatório (com a foto dos dados do relatório)."""
    if d["kpis"]["total"] == 0:
        st.info("Nenhuma solicitação com esses filtros.")
        return
    _kpis(d["kpis"])
    t = {nome: pd.DataFrame(regs) for nome, regs in d["tabelas"].items()}

    # 1 e 2
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("1. Solicitações por serviço")
        df = t["por_servico"]
        st.plotly_chart(_layout(px.bar(df, x="solicitacoes", y="servico", orientation="h", text="solicitacoes",
                                       color_discrete_sequence=[AZUL],
                                       labels={"solicitacoes": "Solicitações", "servico": ""})
                                .update_yaxes(categoryorder="total ascending")
                                .update_xaxes(range=[0, df["solicitacoes"].max() * 1.15])
                                .update_traces(textposition="outside", textangle=0, cliponaxis=False)),
                        use_container_width=True)
        st.dataframe(df.rename(columns={"servico": "Serviço", "solicitacoes": "Solicitações",
                                        "percentual": "% do total"}), hide_index=True, use_container_width=True)
    with c2:
        st.subheader("2. Situação das solicitações")
        df = t["por_situacao"].assign(situacao=lambda x: x["situacao"].map(SITUACOES))
        st.plotly_chart(_layout(px.pie(df, names="situacao", values="solicitacoes", hole=0.55,
                                       color="situacao", color_discrete_map=COR_SITUACAO)),
                        use_container_width=True)
        st.dataframe(df.rename(columns={"situacao": "Situação", "solicitacoes": "Solicitações",
                                        "percentual": "% do total"}), hide_index=True, use_container_width=True)

    # 3
    st.subheader("3. Evolução mensal")
    df = t["evolucao_mensal"]
    longo = df.melt(id_vars="mes", var_name="serie", value_name="quantidade")
    longo["serie"] = longo["serie"].map({"registradas": "Registradas", "respondidas": "Respondidas"})
    st.plotly_chart(_layout(px.line(longo, x="mes", y="quantidade", color="serie", markers=True,
                                    color_discrete_map={"Registradas": AZUL, "Respondidas": VERDE},
                                    labels={"mes": "Mês", "quantidade": "Solicitações", "serie": ""})),
                    use_container_width=True)
    st.dataframe(df.rename(columns={"mes": "Mês", "registradas": "Registradas", "respondidas": "Respondidas"}),
                 hide_index=True, use_container_width=True)

    # 4 e 5
    c4, c5 = st.columns(2)
    with c4:
        st.subheader("4. Decisões humanas por serviço")
        df = t["decisoes_por_servico"]
        if df.empty:
            st.info("Ainda não há decisões de analista registradas.")
        else:
            longo = df.melt(id_vars="servico", var_name="decisao", value_name="quantidade")
            st.plotly_chart(_layout(px.bar(longo, x="servico", y="quantidade", color="decisao", barmode="group",
                                           color_discrete_map={"Aprovações": VERDE, "Reprovações": VERMELHO,
                                                               "Correções": ROXO, "Complementações": LARANJA},
                                           labels={"servico": "", "quantidade": "Decisões", "decisao": ""})),
                            use_container_width=True)
            st.dataframe(df.rename(columns={"servico": "Serviço"}), hide_index=True, use_container_width=True)
        st.caption("Contagem de decisões registradas no histórico (uma solicitação pode ter mais de uma).")
    with c5:
        st.subheader("5. Tempo até a resposta")
        df = t["tempo_por_servico"]
        st.plotly_chart(_layout(px.bar(df, x="servico", y="media_dias", text="media_dias",
                                       color_discrete_sequence=[ROXO],
                                       labels={"servico": "", "media_dias": "Média (dias)"})
                                .update_traces(textposition="outside", textangle=0)),
                        use_container_width=True)
        st.dataframe(df.rename(columns={"servico": "Serviço", "respondidas": "Respondidas",
                                        "media_dias": "Média (dias)", "mediana_dias": "Mediana (dias)",
                                        "em_aberto": "Em aberto"}), hide_index=True, use_container_width=True)
        st.caption("Do registro até a resposta liberada; solicitações em aberto não entram na média.")

    if mostrar_notas and d.get("notas"):
        with st.expander("Como os indicadores são calculados"):
            st.markdown(d["notas"])
