"""Identidade visual inspirada no padrão dos sites do Governo de MT.

Usa apenas cores, tipografia e organização. NÃO usa brasão, logomarca oficial nem domínio
do governo, e mantém o aviso de protótipo acadêmico — a página não pode ser confundida
com o site oficial da SEPLAG.
"""
import streamlit as st

AZUL = "#0048B6"
AZUL_ESCURO = "#152E75"
AZUL_MEDIO = "#08398F"
FUNDO = "#F9F9F9"
CINZA = "#F1F2F5"
TEXTO = "#272727"
VERDE = "#07866D"
AMARELO = "#F2C94C"

ICONES = {  # ícones simples (SVG inline) por serviço
    "SEP01": "M4 4h16v12H4z M8 20h8 M12 16v4",
    "SEP02": "M12 2l3 6 6 1-4.5 4 1 6-5.5-3-5.5 3 1-6L3 9l6-1z",
    "SEP03": "M3 7h18v10H3z M12 9v6 M9 12h6",
    "SEP04": "M6 2h12v20l-3-2-3 2-3-2-3 2z M9 7h6 M9 11h6",
    "SEP05": "M5 3h14v18H5z M8 8h8 M8 12h8 M8 16h5",
    "SEP06": "M4 20h4v-6H4z M10 20h4V10h-4z M16 20h4V4h-4z",
    "SEP07": "M4 5h16v15H4z M4 9h16 M9 3v4 M15 3v4",
    "SEP08": "M3 6h18v12H3z M3 10h18 M7 15h4",
    "SEP09": "M12 12a4 4 0 100-8 4 4 0 000 8z M4 21a8 8 0 0116 0",
    "SEP10": "M4 4h16v16H4z M8 9l3 3 5-5 M8 16h8",
}

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Nunito+Sans:wght@400;600;700;800&display=swap');
html, body, [class*="css"], .stMarkdown, .stButton button, input, textarea, select {{
    font-family: 'Nunito Sans', system-ui, sans-serif !important;
}}
.stApp {{ background: {FUNDO}; }}
header[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding-top: 1rem; max-width: 1200px; }}

/* barra lateral */
section[data-testid="stSidebar"] {{ background: {AZUL_ESCURO}; }}
section[data-testid="stSidebar"] * {{ color: #FFFFFF !important; }}
section[data-testid="stSidebar"] .stRadio label p {{ text-transform: uppercase; font-size: .82rem;
    letter-spacing: .04em; font-weight: 700; }}
section[data-testid="stSidebar"] button {{ background: transparent; border: 1px solid #ffffff88; }}
section[data-testid="stSidebar"] .st-key-botao_dashboard button {{ background: {AZUL}; border: 1px solid #ffffffcc;
    font-weight: 800; letter-spacing: .03em; padding: 10px 0; }}
section[data-testid="stSidebar"] .st-key-botao_dashboard button:hover {{ background: #1f6fe0; }}

/* títulos */
h1, h2, h3 {{ color: {AZUL_ESCURO}; font-weight: 800 !important; }}
.stButton button[kind="primary"], .stFormSubmitButton button {{ background: {AZUL}; border: 0;
    font-weight: 700; border-radius: 6px; }}

/* cabeçalho institucional */
.sp-topo {{ background: {AZUL_ESCURO}; color: #fff; font-size: .78rem; font-weight: 700;
    letter-spacing: .05em; text-transform: uppercase; padding: 6px 18px; border-radius: 8px 8px 0 0;
    display: flex; justify-content: space-between; }}
.sp-banner {{ background: linear-gradient(100deg, {AZUL_MEDIO} 0%, {AZUL} 70%, #1f6fe0 100%);
    color: #fff; padding: 26px 28px 22px; }}
.sp-banner .sigla {{ font-size: .9rem; font-weight: 800; opacity: .85; letter-spacing: .08em; }}
.sp-banner .titulo {{ font-size: 1.9rem; font-weight: 800; line-height: 1.15; margin: 2px 0 4px; }}
.sp-banner .sub {{ font-size: 1rem; opacity: .92; }}
.sp-faixa {{ height: 6px; background: linear-gradient(90deg, {VERDE} 0 33%, {AMARELO} 33% 66%, {AZUL} 66% 100%);
    border-radius: 0 0 8px 8px; margin-bottom: 22px; }}

/* seção "destaques" */
.sp-secao {{ text-align: center; color: {AZUL_ESCURO}; font-weight: 800; font-size: 1.35rem;
    text-transform: uppercase; letter-spacing: .03em; margin: 18px 0 4px; }}
.sp-secao-linha {{ width: 70px; height: 3px; background: {AZUL}; margin: 0 auto 18px; border-radius: 2px; }}
.sp-cards {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 16px; }}
.sp-card {{ background: #fff; border-radius: 10px; padding: 16px 16px 14px; position: relative;
    box-shadow: 0 2px 8px rgba(21,46,117,.08); border: 1px solid #E7E7ED; min-height: 118px; }}
.sp-card .icone {{ position: absolute; top: -14px; right: 14px; width: 38px; height: 38px;
    background: #fff; border-radius: 8px; box-shadow: 0 2px 6px rgba(0,0,0,.12);
    display: flex; align-items: center; justify-content: center; }}
.sp-card .codigo {{ font-size: .72rem; color: #6B6C7E; font-weight: 700; }}
.sp-card .nome {{ font-weight: 800; color: {TEXTO}; font-size: 1.02rem; margin-top: 2px; }}
.sp-card .tags {{ margin-top: 12px; }}
.sp-tag {{ display: inline-block; font-size: .7rem; border: 1px solid #C9CBD6; border-radius: 12px;
    padding: 1px 8px; margin-right: 4px; color: #6B6C7E; }}

/* opções de atendimento */
.sp-opcao {{ background: #fff; border-radius: 10px; padding: 18px 20px; border-left: 5px solid {AZUL};
    box-shadow: 0 2px 8px rgba(21,46,117,.08); height: 100%; }}
.sp-opcao.humano {{ border-left-color: {VERDE}; }}
.sp-opcao h4 {{ margin: 0 0 6px; color: {AZUL_ESCURO}; font-weight: 800; }}
.sp-opcao p {{ margin: 0; color: #505050; }}
.sp-opcao .rotulo {{ font-size: .75rem; font-weight: 700; color: {AZUL}; text-transform: uppercase; margin-top: 10px; }}

.sp-rodape {{ margin-top: 40px; background: {AZUL_ESCURO}; color: #ffffffcc; font-size: .8rem;
    padding: 14px 18px; border-radius: 8px; text-align: center; }}
div[data-testid="stMetric"] {{ background: #fff; border-radius: 10px; padding: 12px 14px;
    border: 1px solid #E7E7ED; box-shadow: 0 2px 6px rgba(21,46,117,.06); }}
div[data-testid="stMetricValue"] {{ color: {AZUL_ESCURO}; font-weight: 800; font-size: 1.7rem; }}
div[data-testid="stMetricLabel"] p {{ white-space: normal; font-size: .82rem; line-height: 1.2; }}
</style>
"""


def aplicar():
    st.markdown(CSS, unsafe_allow_html=True)


def cabecalho(subtitulo: str = "Central de atendimento inteligente ao cidadão e ao servidor",
              titulo: str = "Atendimento ao Cidadão"):
    st.markdown(f"""
    <div class="sp-topo"><span>Protótipo acadêmico · FIC_DEV 2026</span>
         <span>Não é o site oficial do Governo de MT</span></div>
    <div class="sp-banner">
      <div class="sigla">SEPLAG INTELIGENTE</div>
      <div class="titulo">{titulo}</div>
      <div class="sub">{subtitulo}</div>
    </div>
    <div class="sp-faixa"></div>
    """, unsafe_allow_html=True)


def secao(titulo: str):
    st.markdown(f'<div class="sp-secao">{titulo}</div><div class="sp-secao-linha"></div>',
                unsafe_allow_html=True)


def _icone(codigo: str) -> str:
    caminho = ICONES.get(codigo, "M4 4h16v16H4z")
    return (f'<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="{AZUL}" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="{caminho}"/></svg>')


TAGS = {"SEP04": ["Servidor", "Orientação"], "SEP05": ["Servidor", "Orientação"],
        "SEP08": ["Servidor", "Orientação"], "SEP01": ["Cidadão", "Análise"],
        "SEP02": ["Cidadão", "Análise"]}


def cards_servicos(servicos: dict[str, str]):
    cards = "".join(
        f'<div class="sp-card"><div class="icone">{_icone(c)}</div>'
        f'<div class="codigo">{c}</div><div class="nome">{nome}</div>'
        f'<div class="tags">{"".join(f"<span class=sp-tag>{t}</span>" for t in TAGS.get(c, ["Servidor", "Análise"]))}</div></div>'
        for c, nome in servicos.items())
    st.markdown(f'<div class="sp-cards">{cards}</div>', unsafe_allow_html=True)


def rodape():
    st.markdown('<div class="sp-rodape">SEPLAG Inteligente · projeto acadêmico do curso FIC_DEV · '
                'dados pessoais fictícios · respostas da IA revisadas por humanos</div>',
                unsafe_allow_html=True)
