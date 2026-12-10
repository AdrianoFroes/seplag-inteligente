import streamlit as st

import api
import estilo


def mostrar():
    st.markdown(f"### Olá, {st.session_state['nome'].split()[0]}")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("""<div class="sp-opcao"><h4>Tirar dúvidas</h4>
            <p>Converse com a assistente virtual. Respostas fundamentadas em documentos oficiais.</p>
            <div class="rotulo">Atendimento imediato</div></div>""", unsafe_allow_html=True)
    with c2:
        st.markdown("""<div class="sp-opcao humano"><h4>Abrir solicitação</h4>
            <p>Envie documentos e peça uma análise individual. Um analista revisa a resposta.</p>
            <div class="rotulo">Atendimento com revisão humana</div></div>""", unsafe_allow_html=True)

    estilo.secao("Serviços disponíveis")
    try:
        estilo.cards_servicos(api.get("/servicos"))
    except Exception as erro:  # noqa: BLE001
        st.error(erro)
