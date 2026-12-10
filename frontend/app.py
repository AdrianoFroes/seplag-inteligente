"""SEPLAG Inteligente — aplicação única com menus por perfil.
Rodar: streamlit run frontend/app.py
"""
import sys
from pathlib import Path

import streamlit as st

sys.path.append(str(Path(__file__).parent))
import api  # noqa: E402
import estilo  # noqa: E402
from telas.analista import analise_individual, fila, historico  # noqa: E402
from telas.cidadao import assistente, inicio, minhas_solicitacoes, nova_solicitacao  # noqa: E402
from telas.gestor import dashboard, historico_relatorios, relatorios  # noqa: E402
from telas.publico import painel  # noqa: E402

st.set_page_config(page_title="SEPLAG Inteligente", page_icon="🏛️", layout="wide")
estilo.aplicar()

PERFIS = {"CIDADAO": "Cidadão", "ANALISTA": "Analista", "GESTOR": "Gestor"}
TITULOS = {"CIDADAO": "Atendimento ao Cidadão", "ANALISTA": "Central de Análise",
           "GESTOR": "Painel Gerencial"}
SUBTITULOS = {
    "CIDADAO": "Tire dúvidas, abra solicitações e acompanhe seus protocolos",
    "ANALISTA": "Central de análise — revisão humana das respostas individuais",
    "GESTOR": "Painel gerencial — indicadores e relatórios de atendimento",
}

MENUS = {
    "CIDADAO": {
        "Início": inicio.mostrar,
        "Assistente virtual": assistente.mostrar,
        "Nova solicitação": nova_solicitacao.mostrar,
        "Minhas solicitações": minhas_solicitacoes.mostrar,
    },
    "ANALISTA": {
        "Fila de atendimento": fila.mostrar,
        "Análise individual": analise_individual.mostrar,
        "Histórico": historico.mostrar,
    },
    "GESTOR": {
        "Dashboard": dashboard.mostrar,
        "Relatórios gerenciais": relatorios.mostrar,
        "Histórico de relatórios": historico_relatorios.mostrar,
    },
}


def _backend_no_ar() -> bool:
    try:
        api.get("/saude")
        return True
    except Exception:  # noqa: BLE001
        st.error(f"Backend indisponível em {api.API_URL}. Inicie a API (uvicorn) e atualize a página.")
        return False


def _form_entrar():
    with st.form("entrar"):
        email = st.text_input("E-mail")
        senha = st.text_input("Senha", type="password")
        if st.form_submit_button("Entrar", type="primary", use_container_width=True):
            try:
                r = api.post("/auth/login", json={"email": email, "senha": senha})
            except Exception as erro:  # noqa: BLE001
                st.error(erro)
                return
            u = r["usuario"]
            st.session_state.update(token=r["token"], usuario_id=u["id"], nome=u["nome"], perfil=u["perfil"])
            st.rerun()


def _form_cadastro():
    st.caption("O cadastro é para cidadãos. Analistas e gestores recebem acesso da administração.")
    with st.form("cadastro", clear_on_submit=False):
        nome = st.text_input("Nome completo")
        cpf = st.text_input("CPF", placeholder="Somente números")
        email = st.text_input("E-mail")
        c1, c2 = st.columns(2)
        senha = c1.text_input("Senha", type="password", help="Mínimo de 8 caracteres, com letras e números")
        confirmar = c2.text_input("Confirmar senha", type="password")
        aceite = st.checkbox("Declaro que os dados informados são fictícios (ambiente acadêmico de testes).")
        if st.form_submit_button("Criar conta", type="primary", use_container_width=True):
            if not aceite:
                st.warning("Confirme que está usando dados fictícios.")
                return
            try:
                api.post("/auth/cadastro", json={"nome": nome, "cpf": cpf, "email": email,
                                                 "senha": senha, "confirmar_senha": confirmar})
                st.success("Conta criada! Agora entre pela aba **Entrar**.")
            except Exception as erro:  # noqa: BLE001
                st.error(erro)


def tela_login():
    estilo.cabecalho()
    if st.session_state.get("pagina_publica") == "painel":
        painel.mostrar()
        estilo.rodape()
        return
    _, centro, lado = st.columns([0.4, 1.4, 1])
    with centro:
        st.markdown("#### Acesse a plataforma")
        if _backend_no_ar():
            aba_entrar, aba_cadastro = st.tabs(["Entrar", "Criar conta"])
            with aba_entrar:
                _form_entrar()
            with aba_cadastro:
                _form_cadastro()
    with lado:
        st.markdown("""<div class="sp-opcao" style="margin-top:46px"><h4>Transparência</h4>
            <p>Acompanhe os números dos atendimentos da plataforma, sem precisar entrar.</p>
            <div class="rotulo">Acesso público</div></div>""", unsafe_allow_html=True)
        if st.button("📊 Painel de indicadores", use_container_width=True):
            st.session_state["pagina_publica"] = "painel"
            st.rerun()
    estilo.rodape()


def main():
    if "token" not in st.session_state:
        tela_login()
        return
    perfil = st.session_state["perfil"]
    with st.sidebar:
        if st.button("📊 Dashboard", use_container_width=True, key="botao_dashboard"):
            st.session_state["ver_dashboard"] = True
        st.markdown("**SEPLAG INTELIGENTE**")
        st.markdown(f"{st.session_state['nome']}  \n{PERFIS[perfil]}")
        st.divider()
        pagina = st.radio("Menu", list(MENUS[perfil]), label_visibility="collapsed")
        if pagina != st.session_state.get("pagina_menu"):  # escolher outra página fecha o dashboard
            st.session_state["pagina_menu"] = pagina
            st.session_state.pop("ver_dashboard", None)
        st.divider()
        if st.button("Sair"):
            try:
                api.post("/auth/logout")
            except Exception:  # noqa: BLE001
                pass
            st.session_state.clear()
            st.rerun()
    estilo.cabecalho(SUBTITULOS[perfil], TITULOS[perfil])
    try:
        if st.session_state.get("ver_dashboard"):
            if perfil == "GESTOR":
                dashboard.mostrar()  # dashboard completo (restrito ao gestor)
            else:
                painel.mostrar("← Voltar", "ver_dashboard")  # visão agregada, sem dados pessoais
        else:
            MENUS[perfil][pagina]()
    except api.SessaoExpirada as aviso:
        st.warning(aviso)
        st.rerun()
    estilo.rodape()


main()
