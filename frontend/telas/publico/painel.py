"""Painel público de indicadores (transparência). Sem login e sem dados pessoais."""
import pandas as pd
import plotly.express as px
import streamlit as st

import api
import estilo
from telas.gestor.dashboard import COR_SITUACAO, SITUACOES, _layout


def mostrar(rotulo_voltar: str = "← Voltar ao acesso", chave_estado: str = "pagina_publica"):
    if st.button(rotulo_voltar):
        st.session_state.pop(chave_estado, None)
        st.rerun()
    estilo.secao("Painel de indicadores")
    st.caption("Números agregados dos atendimentos da plataforma · dados de teste do protótipo (fictícios)")
    try:
        d = api.get("/publico/indicadores")
    except Exception as erro:  # noqa: BLE001
        st.error(erro)
        return
    k = d["kpis"]
    if not k["total"]:
        st.info("Ainda não há solicitações registradas. Os indicadores aparecem assim que o primeiro "
                "pedido for feito em “Nova solicitação”.")
        return
    c = st.columns(4)
    c[0].metric("Solicitações", k["total"])
    c[1].metric("Respondidas", k["respondidas"])
    c[2].metric("Taxa de resposta", f"{k['taxa_resposta_pct']}%")
    c[3].metric("Tempo médio (dias)", k["tempo_medio_dias"] or "—")

    t = {n: pd.DataFrame(v) for n, v in d["tabelas"].items()}
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### Solicitações por serviço")
        df = t["por_servico"]
        fig = px.bar(df, x="solicitacoes", y="servico", orientation="h", text="solicitacoes",
                     color_discrete_sequence=[estilo.AZUL], labels={"solicitacoes": "Solicitações", "servico": ""})
        fig.update_yaxes(categoryorder="total ascending").update_xaxes(range=[0, df["solicitacoes"].max() * 1.15])
        fig.update_traces(textposition="outside", cliponaxis=False)
        st.plotly_chart(_layout(fig), use_container_width=True)
    with c2:
        st.markdown("#### Situação dos atendimentos")
        df = t["por_situacao"].assign(situacao=lambda x: x["situacao"].map(SITUACOES))
        st.plotly_chart(_layout(px.pie(df, names="situacao", values="solicitacoes", hole=0.55,
                                       color="situacao", color_discrete_map=COR_SITUACAO)),
                        use_container_width=True)

    st.markdown("#### Evolução mensal")
    longo = t["evolucao_mensal"].melt(id_vars="mes", var_name="serie", value_name="quantidade")
    longo["serie"] = longo["serie"].map({"registradas": "Registradas", "respondidas": "Respondidas"})
    st.plotly_chart(_layout(px.line(longo, x="mes", y="quantidade", color="serie", markers=True,
                                    color_discrete_map={"Registradas": estilo.AZUL, "Respondidas": estilo.VERDE},
                                    labels={"mes": "Mês", "quantidade": "Solicitações", "serie": ""})),
                    use_container_width=True)
    st.caption("O painel completo, com decisões, tempos por serviço e relatórios, é restrito a gestores.")
