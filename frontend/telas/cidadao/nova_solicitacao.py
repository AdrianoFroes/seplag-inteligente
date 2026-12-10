"""RF01/RF02 — registro de solicitação com anexos (texto, documento ou áudio)."""
import streamlit as st

import api

TIPOS = ["txt", "pdf", "docx", "json", "csv", "xlsx", "mp3", "wav", "m4a", "ogg", "png", "jpg", "jpeg"]
DESCRICAO_POR_ANEXO = "Solicitação enviada por anexo"  # igual ao backend


def mostrar():
    st.markdown("### Nova solicitação")
    servicos = api.get("/servicos")
    with st.form("nova"):
        categoria = st.selectbox("Serviço", list(servicos), format_func=lambda c: f"{c} — {servicos[c]}")
        concurso = st.text_input("Concurso (se for SEP01)")
        descricao = st.text_area("Descreva sua solicitação",
                                 help="Se preferir, deixe em branco e envie um áudio: ele será transcrito.")
        arquivos = st.file_uploader("Anexos (documentos ou áudio)", type=TIPOS, accept_multiple_files=True)
        enviar = st.form_submit_button("Registrar", type="primary")

    if not enviar:
        return
    descricao = descricao.strip()
    if len(descricao) < 5:
        if not arquivos:
            st.error("Descreva sua solicitação (mínimo de 5 caracteres) ou anexe um arquivo/áudio.")
            return
        descricao = f"{DESCRICAO_POR_ANEXO}: {', '.join(a.name for a in arquivos)}"
    try:
        sol = api.post("/solicitacoes", json={"categoria": categoria, "descricao": descricao,
                                              "concurso": concurso or None})
        protocolo = sol["protocolo"]
        with st.spinner("Lendo os anexos (áudios são transcritos) e preparando a análise..."):
            for arq in arquivos or []:
                r = api.post(f"/solicitacoes/{protocolo}/anexos",
                             files={"arquivo": (arq.name, arq.getvalue())})
                if r.get("erro_leitura"):
                    st.warning(f"{arq.name}: não foi possível ler o arquivo ({r['erro_leitura']}). "
                               "O original foi guardado e será analisado por um servidor.")
                elif r.get("transcricao"):
                    st.info(f"**Transcrição de {arq.name}:**\n\n{r['transcricao']}")
            api.post(f"/solicitacoes/{protocolo}/enviar")
        st.success(f"Solicitação registrada com o protocolo **{protocolo}** e encaminhada para análise. "
                   "Acompanhe em “Minhas solicitações”.")
    except api.SessaoExpirada:
        raise
    except Exception as erro:  # noqa: BLE001
        st.error(erro)
