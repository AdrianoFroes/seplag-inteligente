"""RF10 — o analista confere os 6 blocos e registra a decisão (a IA só propõe)."""
import pandas as pd
import streamlit as st

import api

DECISOES = {
    "Aprovar resposta": "aprovar",
    "Reprovar minuta": "reprovar",
    "Solicitar correção": "solicitar_correcao",
    "Solicitar complementação": "solicitar_complementacao",
}
RESULTADOS = {
    "orientar_com_base_no_acervo": "Orientar o cidadão com base no acervo",
    "solicitar_complementacao": "Pedir complementação ao cidadão",
    "sem_evidencia_no_acervo_revisar": "Sem evidência no acervo — exige análise do servidor",
}
ICONES = {"ok": "✅", "falha": "⚠️", "nao_verificado": "❔"}
REPROCESSAVEIS = {"erro_processamento", "em_correcao", "reprovada", "em_processamento"}


def _reprocessar(protocolo: str):
    try:
        with st.spinner("Reprocessando..."):
            r = api.post(f"/analise/{protocolo}/reprocessar")
        st.success(f"Reprocessado. Situação: {r['situacao']}")
        st.rerun()
    except Exception as erro:  # noqa: BLE001
        st.error(erro)


def mostrar():
    st.markdown("### Análise individual")
    protocolo = st.text_input("Protocolo", st.session_state.get("protocolo_em_analise", ""))
    if not protocolo:
        return
    try:
        d = api.get(f"/analise/{protocolo.strip().upper()}")
    except Exception as erro:  # noqa: BLE001
        st.error(erro)
        return

    dic = d.get("dicionario") or {}
    st.caption(f"{d['protocolo']} · {d['categoria']} · situação: **{d['situacao']}** · "
               f"versão do dicionário: {dic.get('versao', '—')}")
    if d["situacao"] in REPROCESSAVEIS:
        st.info("Esta solicitação pode ser processada de novo (o histórico é mantido).")
        if st.button("Reprocessar agora"):
            _reprocessar(d["protocolo"])

    st.subheader("1. Solicitação do cidadão")
    st.write(d["descricao"])

    st.subheader("2. Documentos enviados")
    if not d["documentos"]:
        st.caption("Sem anexos.")
    for doc in d["documentos"]:
        with st.expander(f"{doc['nome']} ({doc['formato']})"):
            if doc["erro"]:
                st.error(doc["erro"])
            st.text(doc["texto"] or "—")

    st.subheader("3. Dados extraídos")
    dados = {k: v for k, v in dic.get("dados_extraidos", {}).items() if not k.startswith("_")}
    if dados:
        st.dataframe(pd.DataFrame([{"Campo": k, "Valor": v.get("valor"), "Origem": v.get("origem")}
                                   for k, v in dados.items()]), hide_index=True, use_container_width=True)
    else:
        st.caption("Nenhum campo identificado.")
    classif = dic.get("dados_extraidos", {}).get("_classificacao", {})
    if classif:
        st.caption(f"Serviço sugerido pelo texto: {classif.get('sugerida') or 'não identificado'}")

    st.subheader("4. Fundamentação (acervo)")
    if not dic.get("fontes"):
        st.caption("Nenhuma fonte encontrada.")
    for f in dic.get("fontes", []):
        titulo = f"[{f['titulo']}]({f['url']})" if f.get("url") else f["titulo"]
        with st.expander(f"{f['documento_id']} · {f['titulo']}"):
            st.markdown(titulo)
            st.caption(f.get("trecho") or "")

    st.subheader("5. Verificações e pendências")
    for v in dic.get("verificacoes", []):
        st.write(f"{ICONES.get(v['resultado'], '•')} {v['descricao']}")
    for p in dic.get("pendencias", []):
        st.warning(p)
    if dic.get("resultado_proposto"):
        st.markdown(f"**Encaminhamento sugerido pela IA:** "
                    f"{RESULTADOS.get(dic['resultado_proposto'], dic['resultado_proposto'])}")

    st.subheader("6. Minuta")
    if not dic:
        st.info("Ainda sem dicionário de resposta (processamento em andamento).")
        return
    if d["situacao"] != "aguardando_revisao":
        st.text_area("Resposta proposta", dic.get("minuta_resposta") or "", height=200, disabled=True)
        st.caption("Decisão disponível apenas para solicitações em 'aguardando revisão'.")
        return

    minuta = st.text_area("Resposta proposta (editável)", dic.get("minuta_resposta") or "", height=240)
    conferido = [st.checkbox("Conferi o documento original."),
                 st.checkbox("Conferi os dados extraídos."),
                 st.checkbox("Conferi a fundamentação e a resposta proposta.")]
    rotulo = st.radio("Decisão", list(DECISOES), horizontal=True)
    justificativa = st.text_area("Justificativa (obrigatória, exceto para aprovar). "
                                 "Em 'Solicitar complementação', este texto é mostrado ao cidadão.")
    if st.button("Registrar decisão", type="primary"):
        if DECISOES[rotulo] == "aprovar" and not all(conferido):
            st.error("Marque as três conferências antes de aprovar.")
            return
        try:
            r = api.post(f"/analise/{d['protocolo']}/decisao", json={
                "decisao": DECISOES[rotulo], "justificativa": justificativa or None,
                "minuta_editada": minuta})
            st.success(f"Decisão registrada. Situação: {r['situacao']}")
        except Exception as erro:  # noqa: BLE001
            st.error(erro)
