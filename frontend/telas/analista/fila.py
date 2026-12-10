import pandas as pd
import streamlit as st

import api


def mostrar():
    st.markdown("### " + "Fila de atendimento")
    st.caption("Dúvidas respondidas automaticamente pelo chatbot não entram nesta fila.")
    try:
        itens = api.get("/analise/fila")
    except Exception as erro:  # noqa: BLE001
        st.error(erro)
        return
    if not itens:
        st.info("Nenhuma solicitação aguardando revisão.")
        return
    st.dataframe(pd.DataFrame(itens), use_container_width=True, hide_index=True)
    escolhido = st.selectbox("Abrir protocolo", [i["protocolo"] for i in itens])
    if st.button("Abrir análise"):
        st.session_state["protocolo_em_analise"] = escolhido
        st.info("Vá em **Análise individual** no menu.")
