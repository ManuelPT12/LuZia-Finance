"""Pagina de analisis manual — formulario completo para analizar un activo."""

import logging

import streamlit as st

from luzia_finance.core.analysis_result import AnalysisResult
from luzia_finance.core.orchestrator import OrchestratorError, run_analysis
from luzia_finance.ui.analysis_panel import render_analysis
from luzia_finance.ui.common import period_label
from luzia_finance.utils.ui_styles import inject_css, render_hero

inject_css()
logger = logging.getLogger(__name__)

_PERIODS = ["1m", "3m", "6m", "1y", "2y", "3y", "5y", "10y", "max"]

_DEMO_CASES = {
    "TSLA": {
        "ticker": "TSLA",
        "question": "Analiza los principales riesgos del mercado de vehiculos electricos y la exposicion al mercado chino.",
    },
    "AAPL": {
        "ticker": "AAPL",
        "question": "Analiza los principales riesgos de negocio y la exposicion a la cadena de suministro.",
    },
    "MSFT": {
        "ticker": "MSFT",
        "question": "Analiza los riesgos de negocio de Microsoft y la exposicion a los mercados de nube e IA.",
    },
}

for key, default in [
    ("analysis_result", None),
    ("analysis_error", None),
    ("analysis_inputs", None),
    ("chat_history", []),
    ("ma_ticker", ""),
    ("ma_period", "1y"),
    ("ma_question", ""),
]:
    if key not in st.session_state:
        st.session_state[key] = default

# ---------------------------------------------------------------------------
# Formulario de analisis
# ---------------------------------------------------------------------------

render_hero(
    "Análisis manual",
    "Datos de mercado + métricas de riesgo + evidencias documentales",
    dark=True,
)
st.divider()

col_form, col_demo = st.columns([3, 1])

with col_form:
    ticker_input: str = st.text_input(
        "Ticker del activo",
        key="ma_ticker",
        placeholder="Ej: AAPL, TSLA, MSFT",
        help="Simbolo bursatil del activo.",
    )
    period_input: str = st.selectbox(
        "Periodo",
        options=_PERIODS,
        key="ma_period",
        format_func=period_label,
    )
    question_input: str = st.text_area(
        "Pregunta de analisis",
        key="ma_question",
        placeholder="Ej: Cuales son los principales riesgos financieros?",
        height=100,
    )
    analyze_clicked = st.button(
        "Analizar empresa", type="primary", use_container_width=True
    )

with col_demo:
    st.caption("Casos de demo:")
    for demo_key, demo_data in _DEMO_CASES.items():
        if st.button(demo_key, use_container_width=True, key=f"demo_{demo_key}"):
            st.session_state.ma_ticker = demo_data["ticker"]
            st.session_state.ma_question = demo_data["question"]
            st.session_state.ma_period = "1y"
            st.rerun()

st.divider()

# ---------------------------------------------------------------------------
# Ejecucion del analisis
# ---------------------------------------------------------------------------

if analyze_clicked:
    ticker_clean = (st.session_state.ma_ticker or "").strip().upper()
    question_clean = (st.session_state.ma_question or "").strip()
    period_clean = st.session_state.ma_period

    st.session_state.analysis_result = None
    st.session_state.analysis_error = None

    if not ticker_clean:
        st.session_state.analysis_error = "Introduce un ticker valido para continuar."
    elif not question_clean:
        st.session_state.analysis_error = (
            "Escribe una pregunta de analisis para continuar."
        )
    else:
        with st.status("Analizando...", expanded=True) as status:
            try:
                result_new = run_analysis(
                    ticker=ticker_clean,
                    question=question_clean,
                    period=period_clean,
                    on_step=lambda msg: st.write(msg),
                )
                st.session_state.analysis_result = result_new
                st.session_state.analysis_inputs = {
                    "ticker": ticker_clean,
                    "period": period_clean,
                    "question": question_clean,
                }
                st.session_state.analysis_error = None
                st.session_state.chat_history = []
                status.update(
                    label="Análisis completado.", state="complete", expanded=False
                )
                logger.info(
                    "Manual analysis completed: %s / %s", ticker_clean, period_clean
                )
            except OrchestratorError as exc:
                st.session_state.analysis_error = str(exc)
                status.update(
                    label="Error de validación.", state="error", expanded=False
                )
            except Exception as exc:
                logger.exception("Unexpected error during manual analysis")
                st.session_state.analysis_error = f"Error inesperado: {exc}"
                status.update(label="Error inesperado.", state="error", expanded=False)

if st.session_state.analysis_error:
    st.error(st.session_state.analysis_error)

result: AnalysisResult | None = st.session_state.analysis_result
inputs_map: dict | None = st.session_state.analysis_inputs

if result is not None and inputs_map is not None:
    ticker_now = (st.session_state.ma_ticker or "").strip().upper()
    period_now = st.session_state.ma_period
    stale = ticker_now != inputs_map["ticker"] or period_now != inputs_map["period"]
    if stale:
        st.warning(
            f"Los resultados visibles corresponden al análisis de **{inputs_map['ticker']}** "
            f"({inputs_map['period']}). Los parámetros del formulario son distintos. "
            "Ejecuta un nuevo análisis para actualizar."
        )
    render_analysis(result)
    st.divider()
    st.page_link(
        "pages/home.py", label="Ir al asistente para hacer preguntas sobre el informe"
    )
elif not analyze_clicked and result is None:
    st.info(
        "Introduce un ticker, selecciona el periodo y escribe tu pregunta. "
        "Usa los botones de demo para cargar un caso de ejemplo."
    )
