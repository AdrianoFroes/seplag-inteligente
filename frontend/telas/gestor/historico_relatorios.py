"""RF09 — relatórios publicados (aprovados) e trilha de revisões de todos os relatórios."""
import pandas as pd
import streamlit as st

import api
from telas.gestor.relatorios import SITUACAO_REL, _descrever_filtros


def mostrar():
    st.markdown("### Histórico de relatórios")
    try:
        lista = api.get("/relatorios")
    except Exception as erro:  # noqa: BLE001
        st.error(erro)
        return
    if not lista:
        st.info("Nenhum relatório gerado ainda. Use “Relatórios gerenciais”.")
        return
    st.dataframe(pd.DataFrame([{"Código": r["codigo"], "Situação": SITUACAO_REL.get(r["situacao"], r["situacao"]),
                                "Versão": r["versao"], "Período": _descrever_filtros(r["filtros"]),
                                "Versão dos dados": r["versao_dados"], "Atualizado em": r["atualizado_em"]}
                               for r in lista]), hide_index=True, use_container_width=True)

    publicados = [r for r in lista if r["situacao"] == "aprovado"]
    st.markdown("#### Relatórios publicados")
    if not publicados:
        st.caption("Nenhum relatório aprovado ainda.")
    for r in publicados:
        d = api.get(f"/relatorios/{r['codigo']}")
        aprovacao = next((h for h in reversed(d["historico"]) if h["evento"] == "aprovar"), {})
        with st.expander(f"{d['codigo']} · versão {d['versao']} · {_descrever_filtros(d['filtros'])}"):
            st.caption(f"Aprovado em {aprovacao.get('data', '—')} pelo gestor (id {aprovacao.get('responsavel_id')}) · "
                       f"versão dos dados {d['versao_dados']}")
            st.markdown(d["texto"])
            st.download_button("Baixar (.md)", d["texto"], file_name=f"{d['codigo']}.md", key=f"dl_{d['codigo']}")
