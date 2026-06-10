"""Estilos CSS globales y helpers HTML para la interfaz Streamlit de LuzIA Finance."""

import streamlit as st

_CSS = """<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
}

#MainMenu { visibility: hidden; }
footer   { visibility: hidden; }
header   { visibility: hidden; }

.main .block-container {
    padding-top: 1.5rem;
    padding-bottom: 2.5rem;
    max-width: 1200px;
}

/* ===== SIDEBAR ===== */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0A1628 0%, #1A2744 100%) !important;
}
[data-testid="stSidebar"] .stMarkdown p,
[data-testid="stSidebar"] .stMarkdown span,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] small {
    color: #94A3B8 !important;
}
[data-testid="stSidebar"] .stMarkdown strong,
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 {
    color: #E2E8F0 !important;
}
[data-testid="stSidebar"] hr {
    border-color: rgba(255,255,255,0.07) !important;
}
[data-testid="stSidebar"] .stSuccess {
    background: rgba(16,185,129,0.12) !important;
    border: 1px solid rgba(16,185,129,0.25) !important;
}
[data-testid="stSidebar"] .stSuccess p { color: #6EE7B7 !important; }
[data-testid="stSidebar"] .stWarning {
    background: rgba(245,158,11,0.12) !important;
    border: 1px solid rgba(245,158,11,0.25) !important;
}
[data-testid="stSidebar"] .stWarning p { color: #FCD34D !important; }
[data-testid="stSidebar"] .stInfo {
    background: rgba(59,130,246,0.12) !important;
    border: 1px solid rgba(59,130,246,0.25) !important;
}
[data-testid="stSidebar"] .stInfo p { color: #93C5FD !important; }

/* ===== HEADINGS ===== */
h1 {
    font-weight: 700 !important;
    letter-spacing: -0.035em !important;
    color: #0F172A !important;
    line-height: 1.2 !important;
}
h2 {
    font-weight: 600 !important;
    letter-spacing: -0.025em !important;
    color: #1E293B !important;
}
h3 {
    font-weight: 600 !important;
    letter-spacing: -0.02em !important;
    color: #334155 !important;
}

/* ===== METRIC CARDS ===== */
[data-testid="metric-container"] {
    background: #FFFFFF !important;
    border: 1px solid #E2E8F0 !important;
    border-radius: 1rem !important;
    padding: 1.25rem 1rem 1rem !important;
    box-shadow: 0 1px 3px rgba(15,23,42,0.04), 0 1px 2px rgba(15,23,42,0.03) !important;
    transition: box-shadow 0.2s ease, transform 0.18s ease !important;
}
[data-testid="metric-container"]:hover {
    box-shadow: 0 6px 12px rgba(15,23,42,0.08), 0 2px 4px rgba(15,23,42,0.05) !important;
    transform: translateY(-2px) !important;
}

/* ===== CHAT MESSAGES ===== */
.stChatMessage {
    animation: msgSlideIn 0.32s cubic-bezier(0.22, 1, 0.36, 1);
}
@keyframes msgSlideIn {
    from { opacity: 0; transform: translateY(10px); }
    to   { opacity: 1; transform: translateY(0); }
}

/* ===== ALERTS ===== */
div.stAlert {
    border-radius: 0.75rem !important;
}
div.stSuccess {
    background: #F0FDF4 !important;
    border-left: 4px solid #22C55E !important;
}
div.stInfo {
    background: #EFF6FF !important;
    border-left: 4px solid #3B82F6 !important;
}
div.stWarning {
    background: #FFFBEB !important;
    border-left: 4px solid #F59E0B !important;
}
div.stError {
    background: #FEF2F2 !important;
    border-left: 4px solid #EF4444 !important;
}

/* ===== BUTTONS ===== */
button[kind="primary"] {
    background: linear-gradient(135deg, #1D4ED8 0%, #3B82F6 100%) !important;
    border: none !important;
    border-radius: 0.65rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.01em !important;
    box-shadow: 0 2px 4px rgba(29,78,216,0.25), 0 1px 2px rgba(29,78,216,0.15) !important;
    transition: all 0.18s ease !important;
}
button[kind="primary"]:hover {
    box-shadow: 0 8px 16px rgba(29,78,216,0.35), 0 3px 6px rgba(29,78,216,0.2) !important;
    transform: translateY(-1px) !important;
    background: linear-gradient(135deg, #1E40AF 0%, #2563EB 100%) !important;
}
button[kind="primary"]:active {
    transform: translateY(0) !important;
    box-shadow: 0 2px 4px rgba(29,78,216,0.25) !important;
}
button[kind="secondary"] {
    border-radius: 0.65rem !important;
    font-weight: 500 !important;
    border: 1.5px solid #CBD5E1 !important;
    transition: all 0.18s ease !important;
    color: #475569 !important;
}
button[kind="secondary"]:hover {
    border-color: #3B82F6 !important;
    color: #2563EB !important;
    background: #EFF6FF !important;
}

/* ===== TABS ===== */
.stTabs [data-baseweb="tab-list"] {
    background: #F1F5F9 !important;
    border-radius: 0.75rem !important;
    padding: 0.25rem !important;
    gap: 0.2rem !important;
    border: none !important;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 0.5rem !important;
    font-weight: 500 !important;
    font-size: 0.9rem !important;
    transition: background 0.15s ease !important;
    color: #64748B !important;
}
.stTabs [aria-selected="true"] {
    background: #FFFFFF !important;
    box-shadow: 0 1px 3px rgba(0,0,0,0.1), 0 1px 2px rgba(0,0,0,0.06) !important;
    font-weight: 600 !important;
    color: #1E293B !important;
}

/* ===== EXPANDERS ===== */
[data-testid="stExpander"] {
    border: 1px solid #E2E8F0 !important;
    border-radius: 0.75rem !important;
    overflow: hidden !important;
    margin-bottom: 0.35rem !important;
    background: #FFFFFF !important;
    transition: box-shadow 0.2s ease !important;
}
[data-testid="stExpander"]:hover {
    box-shadow: 0 4px 8px rgba(0,0,0,0.06) !important;
}

/* ===== INPUTS ===== */
.stTextInput > div > div > input,
.stTextArea > div > div > textarea {
    border-radius: 0.65rem !important;
    border: 1.5px solid #E2E8F0 !important;
    font-size: 0.95rem !important;
    background: #FFFFFF !important;
    transition: border-color 0.18s ease, box-shadow 0.18s ease !important;
}
.stTextInput > div > div > input:focus,
.stTextArea > div > div > textarea:focus {
    border-color: #3B82F6 !important;
    box-shadow: 0 0 0 3px rgba(59,130,246,0.12) !important;
    outline: none !important;
}
.stSelectbox > div > div {
    border-radius: 0.65rem !important;
    border: 1.5px solid #E2E8F0 !important;
    transition: border-color 0.18s ease !important;
}

/* ===== CHAT INPUT ===== */
.stChatInput > div {
    border-radius: 1.5rem !important;
    border: 2px solid #E2E8F0 !important;
    background: #FFFFFF !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
    box-shadow: 0 1px 4px rgba(0,0,0,0.06) !important;
}
.stChatInput > div:focus-within {
    border-color: #3B82F6 !important;
    box-shadow: 0 0 0 3px rgba(59,130,246,0.12), 0 1px 4px rgba(0,0,0,0.06) !important;
}

/* ===== STATUS WIDGET ===== */
[data-testid="stStatus"] {
    border-radius: 0.875rem !important;
    border: 1px solid #E2E8F0 !important;
    box-shadow: 0 1px 3px rgba(0,0,0,0.04) !important;
}

/* ===== DIVIDERS ===== */
hr {
    border: none !important;
    border-top: 1px solid #F1F5F9 !important;
    margin: 1rem 0 !important;
}

/* ===== BLOCKQUOTE (previews de fragmentos) ===== */
blockquote {
    border-left: 3px solid #3B82F6 !important;
    background: #F8FAFC !important;
    border-radius: 0 0.5rem 0.5rem 0 !important;
    padding: 0.75rem 1rem !important;
    margin: 0.5rem 0 !important;
    color: #475569 !important;
    font-size: 0.88rem !important;
    line-height: 1.7 !important;
}

/* ===== DOWNLOAD BUTTON ===== */
.stDownloadButton > button {
    border-radius: 0.65rem !important;
    border: 1.5px solid #E2E8F0 !important;
    font-weight: 500 !important;
    background: #FFFFFF !important;
    color: #475569 !important;
    transition: all 0.18s ease !important;
}
.stDownloadButton > button:hover {
    border-color: #3B82F6 !important;
    background: #EFF6FF !important;
    color: #2563EB !important;
}

/* ===== CAPTION ===== */
small, .stCaption, [data-testid="stCaptionContainer"] {
    color: #64748B !important;
    font-size: 0.82rem !important;
}

/* ===== SPINNER ===== */
.stSpinner > div {
    border-top-color: #3B82F6 !important;
}

/* ===== PAGE LINKS ===== */
.stPageLink > a {
    border-radius: 0.5rem !important;
    transition: background 0.15s ease !important;
}
.stPageLink > a:hover {
    background: rgba(59,130,246,0.08) !important;
    color: #2563EB !important;
}

/* ===== BORDERED CONTAINERS ===== */
[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 0.875rem !important;
    border: 1px solid #E2E8F0 !important;
    box-shadow: 0 1px 3px rgba(0,0,0,0.04) !important;
    overflow: hidden !important;
}

/* ===== FADE IN ANIMACION ===== */
.block-container > div > div > .stHorizontalBlock {
    animation: sectionFade 0.4s ease-out;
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
    """Renderiza el banner de cabecera con gradiente."""
    if dark:
        bg = "linear-gradient(135deg, #0F172A 0%, #1E3A5F 100%)"
        shadow = "rgba(0,0,0,0.25)"
    else:
        bg = "linear-gradient(135deg, #1D4ED8 0%, #3B82F6 100%)"
        shadow = "rgba(29,78,216,0.25)"
    st.markdown(
        f"""<div style="background:{bg};color:white;padding:1.75rem 2rem 1.5rem;
border-radius:1.25rem;margin-bottom:1rem;box-shadow:0 4px 14px {shadow};">
<div style="font-size:1.75rem;font-weight:700;letter-spacing:-0.03em;line-height:1.2">{title}</div>
<div style="font-size:0.9rem;color:rgba(255,255,255,0.72);margin-top:0.4rem">{subtitle}</div>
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
        f"""<div style="background:linear-gradient(135deg,#0F172A 0%,#1E3A5F 100%);
color:white;padding:1.5rem 2rem;border-radius:1.25rem;margin-bottom:1rem;
box-shadow:0 4px 14px rgba(0,0,0,0.22);display:flex;justify-content:space-between;align-items:center;">
<div>
  <div style="font-size:0.7rem;color:rgba(255,255,255,0.45);text-transform:uppercase;letter-spacing:0.12em;font-weight:500">Activo analizado</div>
  <div style="font-size:2rem;font-weight:700;letter-spacing:-0.04em;margin-top:0.2rem;line-height:1">{ticker}</div>
  <div style="font-size:0.95rem;color:rgba(255,255,255,0.68);margin-top:0.3rem">{name}</div>
  <div style="font-size:0.82rem;color:rgba(255,255,255,0.45);margin-top:0.2rem">{sector}</div>
</div>
<div style="text-align:right">
  <div style="font-size:0.7rem;color:rgba(255,255,255,0.45);text-transform:uppercase;letter-spacing:0.1em;font-weight:500">Periodo</div>
  <div style="font-size:1.4rem;font-weight:600;margin-top:0.2rem">{period}</div>
  <div style="font-size:0.78rem;color:rgba(255,255,255,0.4);margin-top:0.5rem">Confianza:&nbsp;<span style="color:rgba(255,255,255,0.78);font-weight:500">{confidence}</span></div>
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
