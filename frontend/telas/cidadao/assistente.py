"""RF06 — chat. O backend usa o n8n (WF01) se estiver no ar; senão responde sozinho (RAG)."""
import uuid

import streamlit as st

import api

ERRO_AMIGAVEL = ("A assistente está indisponível no momento. Tente novamente em alguns minutos "
                 "ou abra uma solicitação em “Nova solicitação”.")


def _mostrar_fontes(fontes):
    if not fontes:
        return
    with st.expander(f"Fontes consultadas ({len(fontes)})"):
        for f in fontes:
            link = f"[{f['titulo']}]({f['url']})" if f.get("url") else f["titulo"]
            st.markdown(f"- **{f['documento']}** · {link} · acesso em {f.get('data_acesso', '')}")


def mostrar():
    st.markdown("### Assistente virtual")
    st.caption("Sou uma assistente virtual. Respondo com base nos documentos oficiais cadastrados "
               "no acervo e informo a fonte. Não substituo o atendimento oficial da SEPLAG-MT.")
    servicos = api.get("/servicos")
    opcoes = [None] + list(servicos)
    servico = st.selectbox("Assunto (opcional)", opcoes,
                           format_func=lambda c: "Todos os assuntos" if c is None else f"{c} — {servicos[c]}")

    st.session_state.setdefault("chat_sessao", uuid.uuid4().hex[:8])
    st.session_state.setdefault("chat", [])
    for papel, texto, fontes in st.session_state["chat"]:
        with st.chat_message(papel):
            st.write(texto)
            _mostrar_fontes(fontes)

    if pergunta := st.chat_input("Digite sua dúvida"):
        st.session_state["chat"].append(("user", pergunta, []))
        st.chat_message("user").write(pergunta)
        with st.chat_message("assistant"):
            with st.spinner("Consultando os documentos oficiais..."):
                try:
                    r = api.post("/chat", json={"texto": pergunta, "servico": servico,
                                                 "sessao_id": st.session_state["chat_sessao"]})
                    resposta, fontes = r.get("resposta", ERRO_AMIGAVEL), r.get("fontes", [])
                except api.SessaoExpirada:
                    raise
                except Exception:  # noqa: BLE001 — o cidadão não vê erro técnico
                    resposta, fontes = ERRO_AMIGAVEL, []
            st.write(resposta)
            _mostrar_fontes(fontes)
        st.session_state["chat"].append(("assistant", resposta, fontes))
