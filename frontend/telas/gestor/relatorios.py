"""RF08 + RF09 — gerar a minuta do relatório gerencial e revisar (perfil GESTOR)."""
from datetime import date

import pandas as pd
import streamlit as st

import api
from telas.gestor.dashboard import SITUACOES, desenhar

SITUACAO_REL = {"aguardando_revisao": "Aguardando revisão", "aprovado": "Aprovado (publicado)",
                "reprovado": "Reprovado", "em_correcao": "Em correção"}
DECISOES = {"Aprovar e publicar": "aprovar", "Solicitar correção": "solicitar_correcao", "Reprovar": "reprovar"}
ICONES = {"ok": "✅", "falha": "⚠️", "nao_verificado": "❔"}


def _gerar():
    with st.expander("➕ Gerar nova minuta a partir dos indicadores", expanded=False):
        servicos = api.get("/servicos")
        c1, c2 = st.columns(2)
        inicio = c1.date_input("De", date(2026, 7, 1), format="DD/MM/YYYY", key="rel_ini")
        fim = c2.date_input("Até", date.today(), format="DD/MM/YYYY", key="rel_fim")
        cats = st.multiselect("Serviços", list(servicos), format_func=lambda c: servicos[c],
                              placeholder="Todos", key="rel_cats")
        sits = st.multiselect("Situações", list(SITUACOES), format_func=SITUACOES.get,
                              placeholder="Todas", key="rel_sits")
        st.caption("A IA recebe apenas os números agregados do dashboard (nenhum dado pessoal) "
                   "e o texto vai para a sua revisão antes de ser publicado.")
        if st.button("Gerar minuta", type="primary"):
            try:
                with st.spinner("Calculando indicadores e redigindo a minuta..."):
                    r = api.post("/relatorios", json={"inicio": inicio.isoformat(), "fim": fim.isoformat(),
                                                      "categorias": cats or None, "situacoes": sits or None})
                st.session_state["relatorio_aberto"] = r["codigo"]
                st.success(f"Minuta {r['codigo']} gerada e colocada na fila de revisão.")
            except api.SessaoExpirada:
                raise
            except Exception as erro:  # noqa: BLE001
                st.error(erro)


def _descrever_filtros(f: dict) -> str:
    partes = [f"{f.get('inicio') or 'início'} a {f.get('fim') or 'hoje'}"]
    if f.get("categorias"):
        partes.append("serviços " + ", ".join(f["categorias"]))
    if f.get("situacoes"):
        partes.append("situações " + ", ".join(SITUACOES.get(s, s) for s in f["situacoes"]))
    return " · ".join(partes)


def _revisar(codigo: str):
    try:
        r = api.get(f"/relatorios/{codigo}")
    except Exception as erro:  # noqa: BLE001
        st.error(erro)
        return
    st.markdown(f"#### {r['codigo']} · versão {r['versao']} · {SITUACAO_REL.get(r['situacao'], r['situacao'])}")
    st.caption(f"Período e filtros: {_descrever_filtros(r['filtros'])} · versão dos dados: {r['versao_dados']} · "
               f"gerado por: {r['modelo'] or 'texto padrão (sem modelo de linguagem)'}")
    for v in r["verificacoes"]:
        st.write(f"{ICONES.get(v['resultado'], '•')} {v['descricao']}")

    aba_texto, aba_dados, aba_hist = st.tabs(["Minuta", "Dados e gráficos usados", "Histórico de versões"])
    with aba_dados:
        st.caption("Foto dos indicadores no momento da geração (não muda se o banco mudar).")
        desenhar({**r["indicadores"], "notas": r["indicadores"].get("notas")})
    with aba_hist:
        st.dataframe(pd.DataFrame([{"Data": h["data"], "Evento": h["evento"], "De": h["de"], "Para": h["para"],
                                    "Versão": h["versao"], "Responsável (id)": h["responsavel_id"],
                                    "Justificativa": h["justificativa"]} for h in r["historico"]]),
                     hide_index=True, use_container_width=True)
    with aba_texto:
        if r["situacao"] == "aguardando_revisao":
            texto = st.text_area("Texto (editável — edição gera nova versão)", r["texto"], height=380,
                                 key=f"txt_{codigo}_{r['versao']}")
            with st.expander("Pré-visualizar"):
                st.markdown(texto)
            rotulo = st.radio("Decisão", list(DECISOES), horizontal=True, key=f"dec_{codigo}")
            justificativa = st.text_area("Justificativa (obrigatória para reprovar ou solicitar correção; "
                                         "na correção, vira a orientação para a nova versão)",
                                         key=f"jus_{codigo}")
            if st.button("Registrar decisão", type="primary", key=f"btn_{codigo}"):
                try:
                    api.post(f"/relatorios/{codigo}/decisao", json={
                        "decisao": DECISOES[rotulo], "justificativa": justificativa or None, "texto_editado": texto})
                    st.success("Decisão registrada.")
                    st.rerun()
                except api.SessaoExpirada:
                    raise
                except Exception as erro:  # noqa: BLE001
                    st.error(erro)
        else:
            st.markdown(r["texto"])
            if r["situacao"] in ("reprovado", "em_correcao"):
                st.divider()
                ajuda = ("Reprovado: os indicadores serão recalculados." if r["situacao"] == "reprovado"
                         else "Correção: mesmos dados, nova redação seguindo a orientação.")
                orientacao = st.text_area(f"Orientação para a nova versão (opcional). {ajuda}", key=f"ori_{codigo}")
                if st.button("Gerar nova versão", type="primary", key=f"rep_{codigo}"):
                    try:
                        with st.spinner("Gerando nova versão..."):
                            api.post(f"/relatorios/{codigo}/reprocessar", json={"orientacao": orientacao or None})
                        st.rerun()
                    except api.SessaoExpirada:
                        raise
                    except Exception as erro:  # noqa: BLE001
                        st.error(erro)


def mostrar():
    st.markdown("### Relatórios gerenciais")
    st.caption("A IA redige a minuta a partir dos indicadores calculados; só a versão aprovada por você é publicada.")
    _gerar()
    try:
        lista = api.get("/relatorios")
    except Exception as erro:  # noqa: BLE001
        st.error(erro)
        return
    fila = [r for r in lista if r["situacao"] != "aprovado"]
    st.markdown("#### Fila de revisão")
    if not fila:
        st.info("Nenhum relatório aguardando sua revisão.")
        return
    st.dataframe(pd.DataFrame([{"Código": r["codigo"], "Situação": SITUACAO_REL.get(r["situacao"], r["situacao"]),
                                "Versão": r["versao"], "Período": _descrever_filtros(r["filtros"]),
                                "Gerado em": r["criado_em"]} for r in fila]),
                 hide_index=True, use_container_width=True)
    codigos = [r["codigo"] for r in fila]
    atual = st.session_state.get("relatorio_aberto")
    escolhido = st.selectbox("Abrir relatório", codigos, index=codigos.index(atual) if atual in codigos else 0)
    st.divider()
    _revisar(escolhido)
