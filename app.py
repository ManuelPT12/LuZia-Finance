"""LuzIA Finance — Entry point: configuracion global y navegacion."""

import streamlit as st

from luzia_finance.config import USE_SEC_EDGAR
from luzia_finance.ui.common import groq_status
from luzia_finance.utils.logging import setup_logging
from luzia_finance.utils.ui_styles import inject_css

setup_logging()

st.set_page_config(
    page_title="LuzIA Finance",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_css()

# ---------------------------------------------------------------------------
# Session state compartido por todas las paginas
# ---------------------------------------------------------------------------

_DEFAULTS: dict = {
    "chat_history": [],
    "analysis_result": None,
    "comparison_result": None,
    "comparison_assets": [],
    "comparison_period": None,
    "comparison_chart_types": [],
    "awaiting_comparison_assets": [],
    "overview_result": None,
    "overview_ticker": None,
    "overview_period": None,
    "overview_period_request": None,
    "screener_result": None,
    "screener_universe": None,
    "screener_criterion": None,
    "screener_period": None,
    "screener_top_n": 5,
    "chart_only_result": None,
    "last_metric": None,
    "_feedback_given": set(),
    "active_view": "analysis",
    "analysis_inputs": None,
    "analysis_error": None,
    "run_analysis_params": None,
    "awaiting_period_for": None,
    "show_welcome": True,
}
for _k, _v in _DEFAULTS.items():
    if _k not in st.session_state:
        st.session_state[_k] = _v

# ---------------------------------------------------------------------------
# Sidebar global (visible en todas las paginas)
# ---------------------------------------------------------------------------

with st.sidebar:
    st.title("LuzIA Finance")
    st.divider()
    st.caption("Estado del sistema")
    groq_label, groq_sev = groq_status()
    {"success": st.success, "warning": st.warning}[groq_sev](groq_label)
    sec_label = "SEC EDGAR activo" if USE_SEC_EDGAR else "SEC EDGAR desactivado"
    st.caption(sec_label)
    st.divider()
    st.caption("Contenido educativo.  \n**No constituye asesoramiento financiero.**")

# ---------------------------------------------------------------------------
# Navegacion
# ---------------------------------------------------------------------------

pg = st.navigation(
    [
        st.Page("pages/home.py", title="Inicio", default=True),
        st.Page("pages/manual_analysis.py", title="Análisis manual"),
        st.Page("pages/history.py", title="Mis análisis"),
        st.Page("pages/methodology.py", title="Metodología y limitaciones"),
    ]
)
pg.run()
