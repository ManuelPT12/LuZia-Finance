"""Estilos CSS globales y helpers HTML para la interfaz Streamlit de LuzIA Finance.

Identidad visual unica: verdes financieros sobre fondo oscuro elegante, texto
blanco y verdes diferenciados como acento. Toda la paleta se centraliza en el
bloque `:root` para evitar estilos heredados incoherentes.
"""

import streamlit as st

# Paleta definitiva expuesta tambien a Python para los graficos Plotly.
PALETTE = {
    "bg_main": "#06130D",
    "bg_sidebar": "#081A12",
    "bg_card": "#0D2218",
    "bg_card_hover": "#123322",
    "bg_input": "#10291E",
    "bg_elevated": "#163A28",
    "green_primary": "#22C55E",
    "green_bright": "#4ADE80",
    "green_deep": "#15803D",
    "green_muted": "#86EFAC",
    "green_soft": "#DCFCE7",
    "text_primary": "#FFFFFF",
    "text_secondary": "#D1FAE5",
    "text_muted": "#A7C7B5",
    "border_subtle": "rgba(74, 222, 128, 0.24)",
    "border_strong": "rgba(74, 222, 128, 0.55)",
    "warning": "#F59E0B",
    "danger": "#EF4444",
    "info": "#38BDF8",
}

_CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

:root {
    --bg-main: #06130D;
    --bg-sidebar: #081A12;
    --bg-card: #0D2218;
    --bg-card-hover: #123322;
    --bg-input: #10291E;
    --bg-elevated: #163A28;

    --green-primary: #22C55E;
    --green-bright: #4ADE80;
    --green-deep: #15803D;
    --green-muted: #86EFAC;
    --green-soft: #DCFCE7;

    --text-primary: #FFFFFF;
    --text-secondary: #D1FAE5;
    --text-muted: #A7C7B5;

    --border-subtle: rgba(74, 222, 128, 0.24);
    --border-strong: rgba(74, 222, 128, 0.55);

    --warning: #F59E0B;
    --danger: #EF4444;
    --info: #38BDF8;
}

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
}

#MainMenu { visibility: hidden; }
footer   { visibility: hidden; }
header   { visibility: hidden; }

/* ===== FONDO PRINCIPAL ===== */
.stApp,
[data-testid="stAppViewContainer"],
[data-testid="stHeader"],
[data-testid="stMain"] {
    background: var(--bg-main) !important;
    color: var(--text-primary) !important;
}
.main .block-container {
    padding-top: 1.5rem;
    padding-bottom: 2.5rem;
    max-width: 1200px;
    color: var(--text-primary) !important;
}
.stApp p, .stApp li, .stApp span, .stMarkdown { color: var(--text-secondary); }

/* ===== SIDEBAR ===== */
[data-testid="stSidebar"] {
    background: var(--bg-sidebar) !important;
    border-right: 1px solid var(--border-subtle) !important;
}
[data-testid="stSidebar"] .stMarkdown p,
[data-testid="stSidebar"] .stMarkdown span,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] small { color: var(--text-muted) !important; }
[data-testid="stSidebar"] .stMarkdown strong,
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 { color: var(--text-primary) !important; }
[data-testid="stSidebar"] hr { border-color: var(--border-subtle) !important; }
[data-testid="stSidebar"] .stSuccess {
    background: rgba(34,197,94,0.14) !important;
    border: 1px solid var(--border-subtle) !important;
}
[data-testid="stSidebar"] .stSuccess p { color: var(--green-bright) !important; }
[data-testid="stSidebar"] .stWarning {
    background: rgba(245,158,11,0.12) !important;
    border: 1px solid rgba(245,158,11,0.25) !important;
}
[data-testid="stSidebar"] .stWarning p { color: #FCD34D !important; }
[data-testid="stSidebar"] .stInfo {
    background: rgba(56,189,248,0.12) !important;
    border: 1px solid rgba(56,189,248,0.25) !important;
}
[data-testid="stSidebar"] .stInfo p { color: #7DD3FC !important; }

/* ===== HEADINGS ===== */
h1, h2, h3, h4, h5, h6 { color: var(--text-primary) !important; }
h1 { font-weight: 700 !important; letter-spacing: -0.035em !important; line-height: 1.2 !important; }
h2 { font-weight: 600 !important; letter-spacing: -0.025em !important; }
h3 { font-weight: 600 !important; letter-spacing: -0.02em !important; color: var(--text-secondary) !important; }

/* ===== METRIC CARDS ===== */
[data-testid="stMetric"], [data-testid="metric-container"] {
    background: var(--bg-card) !important;
    border: 1px solid var(--border-subtle) !important;
    border-radius: 1rem !important;
    padding: 1.1rem 1rem 0.9rem !important;
    box-shadow: 0 1px 3px rgba(0,0,0,0.45) !important;
    transition: box-shadow 0.2s ease, transform 0.18s ease, border-color 0.18s ease !important;
}
[data-testid="stMetricValue"] { color: var(--text-primary) !important; }
[data-testid="stMetric"] label, [data-testid="metric-container"] label { color: var(--text-muted) !important; }
[data-testid="stMetric"]:hover, [data-testid="metric-container"]:hover {
    box-shadow: 0 6px 16px rgba(34,197,94,0.18) !important;
    transform: translateY(-2px) !important;
    border-color: var(--border-strong) !important;
}

/* ===== CHAT MESSAGES ===== */
.stChatMessage {
    background: var(--bg-card) !important;
    border: 1px solid var(--border-subtle) !important;
    border-radius: 0.9rem !important;
    animation: msgSlideIn 0.32s cubic-bezier(0.22, 1, 0.36, 1);
}
.stChatMessage p, .stChatMessage li, .stChatMessage span { color: var(--text-secondary) !important; }
.stChatMessage strong { color: var(--text-primary) !important; }
/* Avatares: neutros verdes, nunca rojos. */
[data-testid="stChatMessageAvatarUser"],
[data-testid="chatAvatarIcon-user"] {
    background-color: var(--green-deep) !important;
    color: var(--text-primary) !important;
}
[data-testid="stChatMessageAvatarAssistant"],
[data-testid="chatAvatarIcon-assistant"] {
    background-color: var(--green-primary) !important;
    color: #052E16 !important;
}
@keyframes msgSlideIn {
    from { opacity: 0; transform: translateY(10px); }
    to   { opacity: 1; transform: translateY(0); }
}

/* ===== ALERTS / DISCLAIMERS / ESTADOS ===== */
div.stAlert { border-radius: 0.75rem !important; }
div.stSuccess {
    background: rgba(34,197,94,0.12) !important;
    border-left: 4px solid var(--green-bright) !important;
}
div.stInfo {
    background: rgba(56,189,248,0.10) !important;
    border-left: 4px solid var(--info) !important;
}
div.stWarning {
    background: rgba(245,158,11,0.10) !important;
    border-left: 4px solid var(--warning) !important;
}
div.stError {
    background: rgba(239,68,68,0.10) !important;
    border-left: 4px solid var(--danger) !important;
}
div.stAlert p { color: var(--text-secondary) !important; }

/* ===== BUTTONS ===== */
.stButton > button,
button[kind="primary"],
button[kind="secondaryFormSubmit"],
button[kind="primaryFormSubmit"] {
    background: linear-gradient(135deg, var(--green-deep) 0%, var(--green-primary) 100%) !important;
    border: 1px solid var(--border-strong) !important;
    border-radius: 0.65rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.01em !important;
    color: var(--text-primary) !important;
    box-shadow: 0 2px 6px rgba(22,163,74,0.30) !important;
    transition: all 0.18s ease !important;
}
.stButton > button:hover, button[kind="primary"]:hover {
    background: linear-gradient(135deg, var(--green-primary) 0%, var(--green-bright) 100%) !important;
    box-shadow: 0 8px 18px rgba(74,222,128,0.35) !important;
    transform: translateY(-1px) !important;
    color: #052E16 !important;
}
button[kind="secondary"] {
    border-radius: 0.65rem !important;
    font-weight: 500 !important;
    border: 1.5px solid var(--border-subtle) !important;
    background: var(--bg-elevated) !important;
    color: var(--text-secondary) !important;
    transition: all 0.18s ease !important;
}
button[kind="secondary"]:hover {
    border-color: var(--green-bright) !important;
    color: var(--text-primary) !important;
    background: var(--bg-card-hover) !important;
}

/* ===== TABS ===== */
.stTabs [data-baseweb="tab-list"] {
    background: var(--bg-elevated) !important;
    border-radius: 0.75rem !important;
    padding: 0.25rem !important;
    gap: 0.2rem !important;
    border: 1px solid var(--border-subtle) !important;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 0.5rem !important;
    font-weight: 500 !important;
    font-size: 0.9rem !important;
    color: var(--text-muted) !important;
}
.stTabs [aria-selected="true"] {
    background: var(--green-primary) !important;
    font-weight: 600 !important;
    color: #052E16 !important;
}

/* ===== EXPANDERS ===== */
[data-testid="stExpander"] {
    border: 1px solid var(--border-subtle) !important;
    border-radius: 0.75rem !important;
    overflow: hidden !important;
    margin-bottom: 0.35rem !important;
    background: var(--bg-card) !important;
}
[data-testid="stExpander"] summary, [data-testid="stExpander"] p { color: var(--text-secondary) !important; }
[data-testid="stExpander"]:hover { box-shadow: 0 4px 10px rgba(34,197,94,0.14) !important; }

/* ===== INPUTS ===== */
.stTextInput > div > div > input,
.stTextArea > div > div > textarea {
    border-radius: 0.65rem !important;
    border: 1px solid var(--border-subtle) !important;
    font-size: 0.95rem !important;
    background: var(--bg-input) !important;
    color: var(--text-primary) !important;
}
.stTextInput input::placeholder, .stTextArea textarea::placeholder { color: var(--text-muted) !important; }
.stTextInput > div > div > input:focus,
.stTextArea > div > div > textarea:focus {
    border-color: var(--green-bright) !important;
    box-shadow: 0 0 0 3px rgba(74,222,128,0.18) !important;
    outline: none !important;
}
.stSelectbox > div > div {
    border-radius: 0.65rem !important;
    border: 1px solid var(--border-subtle) !important;
    background: var(--bg-input) !important;
}
.stRadio label, .stRadio p { color: var(--text-secondary) !important; }

/* ===== CHAT INPUT ===== */
.stChatInput > div {
    border-radius: 1.5rem !important;
    border: 1px solid rgba(74, 222, 128, 0.35) !important;
    background: var(--bg-input) !important;
    box-shadow: 0 1px 4px rgba(0,0,0,0.35) !important;
}
.stChatInput textarea { color: var(--text-primary) !important; background: transparent !important; }
.stChatInput textarea::placeholder { color: var(--text-muted) !important; }
.stChatInput > div:focus-within {
    border-color: var(--green-bright) !important;
    box-shadow: 0 0 0 3px rgba(74,222,128,0.18) !important;
}
.stChatInput button {
    background: var(--green-primary) !important;
    color: #052E16 !important;
    border-radius: 0.9rem !important;
}
.stChatInput button:hover { background: var(--green-bright) !important; }

/* ===== STATUS WIDGET ===== */
[data-testid="stStatus"] {
    border-radius: 0.875rem !important;
    border: 1px solid var(--border-subtle) !important;
    background: var(--bg-card) !important;
}

/* ===== DATAFRAME / TABLAS ===== */
[data-testid="stDataFrame"], [data-testid="stTable"] {
    border: 1px solid var(--border-subtle) !important;
    border-radius: 0.75rem !important;
    background: var(--bg-card) !important;
}
[data-testid="stDataFrame"] * { color: var(--text-secondary) !important; }

/* ===== DIVIDERS ===== */
hr {
    border: none !important;
    border-top: 1px solid var(--border-subtle) !important;
    margin: 1rem 0 !important;
}

/* ===== BLOCKQUOTE ===== */
blockquote {
    border-left: 3px solid var(--green-bright) !important;
    background: var(--bg-elevated) !important;
    border-radius: 0 0.5rem 0.5rem 0 !important;
    padding: 0.75rem 1rem !important;
    margin: 0.5rem 0 !important;
    color: var(--text-secondary) !important;
    font-size: 0.88rem !important;
    line-height: 1.7 !important;
}

/* ===== DOWNLOAD BUTTON ===== */
.stDownloadButton > button {
    border-radius: 0.65rem !important;
    border: 1px solid var(--border-strong) !important;
    font-weight: 600 !important;
    background: var(--green-deep) !important;
    color: var(--text-primary) !important;
}
.stDownloadButton > button:hover {
    border-color: var(--green-bright) !important;
    background: var(--green-primary) !important;
    color: #052E16 !important;
}

/* ===== CAPTION ===== */
small, .stCaption, [data-testid="stCaptionContainer"] {
    color: var(--text-muted) !important;
    font-size: 0.82rem !important;
}

/* ===== SPINNER ===== */
.stSpinner > div { border-top-color: var(--green-bright) !important; }

/* ===== PAGE LINKS ===== */
.stPageLink > a { border-radius: 0.5rem !important; color: var(--text-secondary) !important; }
.stPageLink > a:hover { background: rgba(34,197,94,0.12) !important; color: var(--green-bright) !important; }

/* ===== BORDERED CONTAINERS ===== */
[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 0.875rem !important;
    border: 1px solid var(--border-subtle) !important;
    background: var(--bg-card) !important;
    overflow: hidden !important;
}

/* ===== BADGE DE TIPO DE RESPUESTA ===== */
.luzia-badge {
    display: inline-block;
    padding: 0.12rem 0.6rem;
    border-radius: 999px;
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    background: rgba(34, 197, 94, 0.16);
    color: var(--green-muted);
    border: 1px solid var(--border-subtle);
}

@keyframes sectionFade {
    from { opacity: 0.5; transform: translateY(4px); }
    to   { opacity: 1;   transform: translateY(0); }
}
</style>"""


def inject_css() -> None:
    """Inyecta el tema CSS global en la pagina actual."""
    st.markdown(_CSS, unsafe_allow_html=True)


def render_hero(title: str, subtitle: str, dark: bool = False) -> None:
    """Renderiza el banner de cabecera con gradiente verde financiero."""
    if dark:
        bg = "linear-gradient(135deg, #06130D 0%, #14532D 100%)"
        shadow = "rgba(0,0,0,0.4)"
    else:
        bg = "linear-gradient(135deg, #14532D 0%, #15803D 45%, #22C55E 100%)"
        shadow = "rgba(34,197,94,0.28)"
    st.markdown(
        f"""<div style="background:{bg};color:white;padding:1.75rem 2rem 1.5rem;
border-radius:1.25rem;margin-bottom:1rem;box-shadow:0 4px 16px {shadow};">
<div style="font-size:1.75rem;font-weight:700;letter-spacing:-0.03em;line-height:1.2">{title}</div>
<div style="font-size:0.9rem;color:rgba(255,255,255,0.82);margin-top:0.4rem">{subtitle}</div>
</div>""",
        unsafe_allow_html=True,
    )


def render_company_card(
    ticker: str,
    name: str,
    sector: str,
    period: str,
    confidence: str,
) -> None:
    """Renderiza la tarjeta oscura con informacion del activo analizado."""
    st.markdown(
        f"""<div style="background:linear-gradient(135deg,#06130D 0%,#14532D 100%);
color:white;padding:1.5rem 2rem;border-radius:1.25rem;margin-bottom:1rem;
border:1px solid rgba(74,222,128,0.24);
box-shadow:0 4px 14px rgba(0,0,0,0.35);display:flex;justify-content:space-between;align-items:center;">
<div>
  <div style="font-size:0.7rem;color:rgba(167,199,181,0.85);text-transform:uppercase;letter-spacing:0.12em;font-weight:500">Activo analizado</div>
  <div style="font-size:2rem;font-weight:700;letter-spacing:-0.04em;margin-top:0.2rem;line-height:1">{ticker}</div>
  <div style="font-size:0.95rem;color:rgba(255,255,255,0.78);margin-top:0.3rem">{name}</div>
  <div style="font-size:0.82rem;color:rgba(167,199,181,0.85);margin-top:0.2rem">{sector}</div>
</div>
<div style="text-align:right">
  <div style="font-size:0.7rem;color:rgba(167,199,181,0.85);text-transform:uppercase;letter-spacing:0.1em;font-weight:500">Periodo</div>
  <div style="font-size:1.4rem;font-weight:600;margin-top:0.2rem">{period}</div>
  <div style="font-size:0.78rem;color:rgba(167,199,181,0.7);margin-top:0.5rem">Confianza:&nbsp;<span style="color:rgba(255,255,255,0.85);font-weight:500">{confidence}</span></div>
</div>
</div>""",
        unsafe_allow_html=True,
    )


def _risk_label(volatility: float) -> tuple[str, str]:
    """Retorna (etiqueta, delta_color) segun nivel de volatilidad anualizada."""
    if volatility < 0.15:
        return "Riesgo bajo", "normal"
    if volatility < 0.30:
        return "Riesgo moderado", "off"
    return "Riesgo alto", "inverse"
