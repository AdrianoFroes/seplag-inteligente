"""RF01 — acompanhamento. A resposta só aparece depois de aprovada pelo analista (RF10)."""
import streamlit as st

import api
from telas.cidadao.nova_solicitacao import TIPOS

ROTULOS = {
    "recebida": "Recebida", "em_processamento": "Em processamento",
    "aguardando_revisao": "Em análise", "aprovada": "Aprovada", "respondida": "Respondida",
    "aguardando_complementacao": "Aguardando complementação", "erro_processamento": "Em processamento",
    "reprovada": "Em análise", "em_correcao": "Em análise",
}


def mostrar():
    st.markdown("### " + "Minhas solicitações")
    try:
        lista = api.get("/solicitacoes/minhas")
    except Exception as erro:  # noqa: BLE001
        st.error(erro)
        return
    if not lista:
        st.info("Você ainda não tem solicitações.")
    for s in lista:
        with st.expander(f"{s['protocolo']} · {s['categoria']} · {ROTULOS.get(s['situacao'], s['situacao'])}"):
            st.write(s["descricao"])
            if s.get("resposta_publica"):
                st.success(s["resposta_publica"])
            if s["situacao"] == "aguardando_complementacao":
                _complementar(s["protocolo"])


def _complementar(protocolo: str):
    """RF01 — responder às pendências pedidas pelo analista."""
    try:
        p = api.get(f"/solicitacoes/{protocolo}/pendencias")
    except Exception as erro:  # noqa: BLE001
        st.error(erro)
        return
    st.warning("Precisamos de mais informações para continuar a análise.")
    if p.get("mensagem"):
        st.markdown(f"**Mensagem do analista:** {p['mensagem']}")
    for item in p.get("pendencias", []):
        st.markdown(f"- {item}")
    with st.form(f"compl_{protocolo}"):
        texto = st.text_area("Sua resposta")
        arquivos = st.file_uploader("Anexos (opcional)", type=TIPOS, accept_multiple_files=True,
                                    key=f"arq_{protocolo}")
        if not st.form_submit_button("Enviar complementação", type="primary"):
            return
    if len(texto.strip()) < 2 and not arquivos:
        st.error("Escreva sua resposta ou anexe um arquivo.")
        return
    try:
        with st.spinner("Enviando e reprocessando sua solicitação..."):
            if texto.strip():
                api.post(f"/solicitacoes/{protocolo}/complementacao", json={"texto": texto})
            for arq in arquivos or []:
                api.post(f"/solicitacoes/{protocolo}/anexos", files={"arquivo": (arq.name, arq.getvalue())})
            api.post(f"/solicitacoes/{protocolo}/enviar")
        st.success("Complementação enviada. Sua solicitação voltou para análise.")
        st.rerun()
    except api.SessaoExpirada:
        raise
    except Exception as erro:  # noqa: BLE001
        st.error(erro)
