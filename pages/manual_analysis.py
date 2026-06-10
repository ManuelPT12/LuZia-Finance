"""Pagina de analisis manual — formulario completo para analizar un activo."""

import logging
import re as _re

import streamlit as st

from luzia_finance.core.analysis_result import AnalysisResult
from luzia_finance.core.orchestrator import OrchestratorError, run_analysis
from luzia_finance.utils.logging import setup_logging
from luzia_finance.utils.ui_styles import (
    _risk_label,
    inject_css,
    render_company_card,
    render_hero,
)

setup_logging()
inject_css()
logger = logging.getLogger(__name__)

_PERIODS = ["1m", "3m", "6m", "1y", "2y", "3y", "5y", "10y", "max"]
_PERIOD_LABELS: dict[str, str] = {
    "1m": "1 mes",
    "3m": "3 meses",
    "6m": "6 meses",
    "1y": "1 ano",
    "2y": "2 anos",
    "3y": "3 anos",
    "5y": "5 anos",
    "10y": "10 anos",
    "max": "Historico completo",
}


def _period_label(period: str) -> str:
    if period in _PERIOD_LABELS:
        return _PERIOD_LABELS[period]
    m = _re.match(r"^(\d+)([my])$", period)
    if m:
        n, unit = m.group(1), m.group(2)
        if unit == "y":
            return f"{n} ano{'s' if int(n) != 1 else ''}"
        return f"{n} mes{'es' if int(n) != 1 else ''}"
    return period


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
# Helpers de renderizado
# ---------------------------------------------------------------------------


def _source_state(source: str) -> tuple[str, str]:
    if source == "yfinance":
        return "Datos obtenidos en tiempo real (yfinance / Yahoo Finance)", "success"
    if source == "cache":
        return "Datos cargados desde cache local (yfinance / Yahoo Finance)", "info"
    return (
        "Datos simulados — activo no identificado en las fuentes disponibles",
        "warning",
    )


def _create_zip(report_path, chart_paths: dict) -> bytes:
    import io
    import zipfile
    from pathlib import Path

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        if report_path.exists():
            zf.write(report_path, "report.md")
        for _name, path in chart_paths.items():
            if isinstance(path, Path) and path.exists():
                zf.write(path, f"charts/{path.name}")
    buf.seek(0)
    return buf.read()


def _render_asset_summary(result: AnalysisResult) -> None:
    confidence_map = {"full": "Medio", "limited": "Bajo", "unknown": "Bajo"}
    confidence = confidence_map.get(result.asset.status.value, "Bajo")
    render_company_card(
        ticker=result.asset.ticker,
        name=result.asset.name,
        sector=result.asset.sector,
        period=_period_label(result.period),
        confidence=confidence,
    )
    st.caption(f"Pregunta analizada: {result.question}")
    label, severity = _source_state(result.data_source)
    {"success": st.success, "info": st.info, "warning": st.warning}[severity](
        f"Origen de datos: {label}"
    )
    sec_src = getattr(result, "sec_source", "none")
    if sec_src == "official":
        st.success("Documentacion SEC EDGAR: 10-K oficial indexado y disponible.")
    elif sec_src == "cached":
        st.info("Documentacion SEC EDGAR: 10-K oficial reutilizado desde cache.")
    elif sec_src == "failed":
        st.warning("SEC EDGAR no disponible. Usando corpus documental de fallback.")


def _render_metrics(result: AnalysisResult) -> None:
    m = result.metrics
    tag = " (sim.)" if m.simulated else ""
    risk_lbl, risk_dc = _risk_label(m.volatility_annualized)
    ret = m.mean_return_annualized
    cols = st.columns(5)
    cols[0].metric(
        f"Volatilidad anualizada{tag}",
        f"{m.volatility_annualized:.2%}",
        delta=risk_lbl,
        delta_color=risk_dc,
    )
    cols[1].metric(f"VaR historico 95 %{tag}", f"{m.var_95_hist:.2%}")
    cols[2].metric(f"Drawdown maximo{tag}", f"{m.max_drawdown:.2%}")
    cols[3].metric(
        f"Retorno medio anualizado{tag}",
        f"{ret:.2%}",
        delta="Positivo" if ret >= 0 else "Negativo",
        delta_color="normal" if ret >= 0 else "inverse",
    )
    cols[4].metric("Dias analizados", str(m.n_periods))
    if m.simulated:
        st.caption(f"Nota: {m.note}")


def _render_charts(result: AnalysisResult) -> None:
    tab_price, tab_ret, tab_dd = st.tabs(
        ["Evolucion del precio", "Retornos diarios", "Drawdown"]
    )
    for tab, key in [(tab_price, "price"), (tab_ret, "returns"), (tab_dd, "drawdown")]:
        with tab:
            path = result.chart_paths.get(key)
            if path and path.exists():
                st.image(str(path), use_container_width=True)
            else:
                st.info("Grafico no disponible para esta consulta.")


def _render_report(result: AnalysisResult) -> None:
    if result.report_path.exists():
        st.markdown(result.report_path.read_text(encoding="utf-8"))
    else:
        st.warning("El informe no pudo cargarse.")


def _render_fragments(result: AnalysisResult) -> None:
    if not result.fragments:
        st.info(
            "No se recuperaron evidencias documentales para este activo. "
            "El RAG local cubre: AAPL, MSFT, GOOGL y TSLA (documentos sinteticos)."
        )
        return

    official_count = sum(1 for f in result.fragments if f.es_oficial)
    synthetic_count = len(result.fragments) - official_count

    if official_count > 0:
        st.success(
            f"Fuente oficial SEC EDGAR: {official_count} fragmento{'s' if official_count != 1 else ''}"
        )
    if synthetic_count > 0:
        st.info(
            f"Corpus sintetico de validacion: {synthetic_count} fragmento{'s' if synthetic_count != 1 else ''}"
        )

    for i, frag in enumerate(result.fragments, 1):
        badge = "[OFICIAL]" if frag.es_oficial else "[SINTETICO]"
        with st.expander(
            f"[{i}] {badge} {frag.fuente}  —  Relevancia: {frag.score:.2f}",
            expanded=False,
        ):
            c1, c2, c3 = st.columns(3)
            c1.caption(f"Empresa: {frag.empresa}")
            c2.caption(f"Fecha: {frag.fecha}")
            c3.caption(f"Tipo: {frag.tipo_documento}")
            if frag.es_oficial and frag.section:
                st.caption(f"Seccion: {frag.section}")
            if frag.es_oficial and frag.url_origen:
                st.caption(f"Fuente SEC: {frag.url_origen}")
            preview = frag.content[:600] + ("..." if len(frag.content) > 600 else "")
            st.markdown(f"> {preview}")


def _render_limitations() -> None:
    with st.expander("Limitaciones del analisis", expanded=False):
        st.info(
            "- **Datos de mercado:** yfinance / Yahoo Finance. No auditados para uso profesional.\n"
            "- **Metricas historicas:** no predicen comportamiento futuro.\n"
            "- **Documentos RAG:** sinteticos y no oficiales, creados para el TFM.\n"
            "- **Sin asesoramiento financiero:** el sistema no recomienda comprar, vender ni mantener activos.\n"
            "- **Uso academico:** prototipo de investigacion universitaria (TFM)."
        )


def _render_download(result: AnalysisResult) -> None:
    col1, col2 = st.columns(2)
    if result.report_path.exists():
        col1.download_button(
            label="Descargar informe (Markdown)",
            data=result.report_path.read_text(encoding="utf-8"),
            file_name=f"luzia_{result.asset.ticker}_{result.period}.md",
            mime="text/markdown",
            use_container_width=True,
        )
    zip_data = _create_zip(result.report_path, result.chart_paths)
    col2.download_button(
        label="Descargar paquete (ZIP)",
        data=zip_data,
        file_name=f"luzia_{result.asset.ticker}_{result.period}.zip",
        mime="application/zip",
        use_container_width=True,
    )


def _render_results(result: AnalysisResult) -> None:
    st.subheader("Resumen del activo")
    _render_asset_summary(result)
    st.divider()
    st.subheader("Metricas de riesgo")
    _render_metrics(result)
    st.divider()
    st.subheader("Graficos")
    _render_charts(result)
    st.divider()
    st.subheader("Informe generado")
    _render_report(result)
    st.divider()
    st.subheader(f"Evidencias documentales ({len(result.fragments)} fragmentos)")
    _render_fragments(result)
    st.divider()
    _render_limitations()
    st.divider()
    st.subheader("Descargar resultados")
    _render_download(result)


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

with st.sidebar:
    st.title("LuzIA Finance")
    st.caption("Analisis manual")
    st.divider()
    st.page_link("app.py", label="Inicio")
    st.page_link("pages/manual_analysis.py", label="Analisis manual")
    st.page_link("pages/history.py", label="Mis analisis")
    st.page_link("pages/methodology.py", label="Metodologia y limitaciones")
    st.divider()
    st.caption(
        "Corpus RAG: AAPL, MSFT, GOOGL, TSLA (documentos sinteticos academicos).  \n"
        "**No constituye asesoramiento financiero.**"
    )


# ---------------------------------------------------------------------------
# Formulario de analisis
# ---------------------------------------------------------------------------

render_hero(
    "Analisis manual",
    "Datos de mercado + metricas de riesgo + evidencias documentales · No constituye asesoramiento financiero",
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
        format_func=_period_label,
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
                    label="Analisis completado.", state="complete", expanded=False
                )
                logger.info(
                    "Manual analysis completed: %s / %s", ticker_clean, period_clean
                )
            except OrchestratorError as exc:
                st.session_state.analysis_error = str(exc)
                status.update(
                    label="Error de validacion.", state="error", expanded=False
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
            f"Los resultados visibles corresponden al analisis de **{inputs_map['ticker']}** "
            f"({inputs_map['period']}). Los parametros del formulario son distintos. "
            "Ejecuta un nuevo analisis para actualizar."
        )
    _render_results(result)
    st.divider()
    st.page_link(
        "app.py", label="Ir al asistente para hacer preguntas sobre el informe"
    )
elif not analyze_clicked and result is None:
    st.info(
        "Introduce un ticker, selecciona el periodo y escribe tu pregunta. "
        "Usa los botones de demo para cargar un caso de ejemplo."
    )
