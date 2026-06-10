"""LuzIA Finance — Asistente financiero conversacional."""

import logging

import streamlit as st

from luzia_finance.core.analysis_result import AnalysisResult
from luzia_finance.core.orchestrator import OrchestratorError, run_analysis
from luzia_finance.core.resolver import resolve_ticker
from luzia_finance.llm.general_chat import chat_general
from luzia_finance.llm.intent_router import (
    IntentType,
    extract_period,
    extract_ticker,
    route_intent,
)
from luzia_finance.utils.logging import setup_logging
from luzia_finance.utils.ui_styles import (
    _risk_label,
    inject_css,
    render_company_card,
    render_hero,
)

setup_logging()
logger = logging.getLogger(__name__)

st.set_page_config(
    page_title="LuzIA Finance",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_css()

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_PERIOD_LABELS_FIXED: dict[str, str] = {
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
    import re

    if period in _PERIOD_LABELS_FIXED:
        return _PERIOD_LABELS_FIXED[period]
    m = re.match(r"^(\d+)([my])$", period)
    if m:
        n, unit = m.group(1), m.group(2)
        if unit == "y":
            return f"{n} ano{'s' if int(n) != 1 else ''}"
        return f"{n} mes{'es' if int(n) != 1 else ''}"
    return period


_SUGGESTED_GENERAL = [
    "Que diferencia hay entre volatilidad y drawdown?",
    "Que es el VaR?",
    "Como funciona un ETF?",
    "Que riesgos tiene una empresa tecnologica?",
]

_SUGGESTED_ACTIVE = [
    "Resumelo en 3 puntos",
    "Por que el riesgo se considera alto?",
    "Cuales son las limitaciones del analisis?",
    "Que evidencias documentales hay?",
]

_WELCOME = (
    "Soy **LuzIA Finance**, asistente educativo para el analisis financiero.  \n\n"
    "Puedo ayudarte a:  \n"
    "- Analizar empresas cotizadas: metricas de riesgo, graficos historicos y evidencias documentales  \n"
    "- Explicar conceptos como VaR, drawdown, volatilidad o beta  \n"
    "- Responder preguntas sobre el informe activo  \n\n"
    "Para empezar escribe, por ejemplo:  \n"
    "**Analiza Apple en 2 anos** — o — **Que es el VaR?**"
)

# ---------------------------------------------------------------------------
# Session state
# ---------------------------------------------------------------------------

_DEFAULTS: dict = {
    "chat_history": [],
    "analysis_result": None,
    "analysis_inputs": None,
    "analysis_error": None,
    "run_analysis_params": None,  # {ticker, period, question} listo para ejecutar
    "awaiting_period_for": None,  # {ticker, name, question} esperando periodo del usuario
    "show_welcome": True,
}

for _k, _v in _DEFAULTS.items():
    if _k not in st.session_state:
        st.session_state[_k] = _v

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _data_source_badge(source: str) -> tuple[str, str]:
    if source == "yfinance":
        return "Datos en tiempo real (yfinance)", "success"
    if source == "cache":
        return "Datos desde cache local (yfinance)", "info"
    return "Datos simulados — activo no reconocido", "warning"


def _groq_status() -> tuple[str, str]:
    from luzia_finance.config import GROQ_API_KEY, USE_LLM

    if USE_LLM and GROQ_API_KEY:
        return "LLM activo (Groq / qwen3-32b)", "success"
    return "Modo local — sin LLM activo", "warning"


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
    cols[1].metric(f"VaR hist. 95 %{tag}", f"{m.var_95_hist:.2%}")
    cols[2].metric(f"Drawdown maximo{tag}", f"{m.max_drawdown:.2%}")
    cols[3].metric(
        f"Retorno med. anualizado{tag}",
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
                st.info("Grafico no disponible.")


def _render_report(result: AnalysisResult) -> None:
    if result.report_path.exists():
        st.markdown(result.report_path.read_text(encoding="utf-8"))
    else:
        st.warning("El informe no pudo cargarse.")


def _render_fragments(result: AnalysisResult) -> None:
    if not result.fragments:
        st.info(
            "No se recuperaron evidencias documentales para este activo. "
            "El RAG local cubre: AAPL, MSFT, GOOGL y TSLA (corpus sintetico academico)."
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


def _get_current_price_response(ticker: str) -> str:
    try:
        from luzia_finance.market_data.fetcher import get_prices

        series = get_prices(ticker=ticker, period="5d")
        if series and not series.is_empty():
            last = series.records[-1]
            return (
                f"Ultimo precio de cierre disponible para **{ticker}**: "
                f"**{last.close:.2f}** ({last.date}).  \n"
                f"Fuente: {series.source} (yfinance / Yahoo Finance).  \n\n"
                f"Este dato corresponde al cierre del ultimo dia de mercado disponible, "
                f"no es una cotizacion en tiempo real. "
                f"No constituye asesoramiento financiero."
            )
    except Exception as exc:
        logger.info("current_price fetch failed for %s: %s", ticker, exc)
    return (
        f"No he podido obtener el precio actual de **{ticker}** en este momento.  \n"
        f"Para analizar el historial y las metricas de riesgo escribe: "
        f"**'Analiza {ticker} en 1y'**."
    )


def _render_news_inline(ticker: str) -> None:
    from luzia_finance.news.fetcher import get_news

    try:
        articles = get_news(ticker=ticker, max_items=5)
    except Exception as exc:
        logger.warning("Error fetching news for %s: %s", ticker, exc)
        articles = []

    if not articles:
        st.info(
            f"No hay noticias disponibles para {ticker}. "
            "yfinance puede no devolver noticias para todos los tickers."
        )
        return

    st.caption(
        "Noticias externas (yfinance / Yahoo Finance). "
        "No son evidencias RAG verificadas. No constituyen base para decisiones de inversion."
    )
    for article in articles:
        with st.container(border=True):
            title_display = article.title or "(Sin titulo)"
            if article.link:
                st.markdown(f"**[{title_display}]({article.link})**")
            else:
                st.markdown(f"**{title_display}**")
            meta = " | ".join(p for p in [article.publisher, article.published_at] if p)
            if meta:
                st.caption(meta)
            if article.summary:
                st.markdown(article.summary[:280])


def _render_download(result: AnalysisResult) -> None:
    import io
    import zipfile
    from pathlib import Path

    col1, col2 = st.columns(2)
    if result.report_path.exists():
        col1.download_button(
            label="Descargar informe (Markdown)",
            data=result.report_path.read_text(encoding="utf-8"),
            file_name=f"luzia_{result.asset.ticker}_{result.period}.md",
            mime="text/markdown",
            use_container_width=True,
        )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        if result.report_path.exists():
            zf.write(result.report_path, "report.md")
        for _name, path in result.chart_paths.items():
            if isinstance(path, Path) and path.exists():
                zf.write(path, f"charts/{path.name}")
    buf.seek(0)
    col2.download_button(
        label="Descargar paquete (ZIP)",
        data=buf.read(),
        file_name=f"luzia_{result.asset.ticker}_{result.period}.zip",
        mime="application/zip",
        use_container_width=True,
    )


def _render_active_analysis(result: AnalysisResult) -> None:
    confidence_map = {"full": "Medio", "limited": "Bajo", "unknown": "Bajo"}
    confidence = confidence_map.get(result.asset.status.value, "Bajo")
    render_company_card(
        ticker=result.asset.ticker,
        name=result.asset.name,
        sector=result.asset.sector,
        period=_period_label(result.period),
        confidence=confidence,
    )
    st.caption(f"Pregunta: {result.question}")
    label, severity = _data_source_badge(result.data_source)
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

    st.divider()
    _render_metrics(result)
    st.divider()

    tab_charts, tab_report, tab_docs, tab_news, tab_dl = st.tabs(
        ["Graficos", "Informe", "Evidencias RAG", "Noticias recientes", "Descargar"]
    )
    with tab_charts:
        _render_charts(result)
    with tab_report:
        _render_report(result)
    with tab_docs:
        st.caption(
            "Fragmentos del corpus documental local (RAG). "
            "Documentos sinteticos para validacion academica del TFM."
        )
        _render_fragments(result)
    with tab_news:
        _render_news_inline(result.asset.ticker)
    with tab_dl:
        _render_download(result)

    with st.expander("Limitaciones del analisis", expanded=False):
        st.info(
            "- Datos de mercado: yfinance / Yahoo Finance. No auditados para uso profesional.\n"
            "- Metricas historicas: no predicen comportamiento futuro.\n"
            "- Documentos RAG: sinteticos y no oficiales, creados para el TFM.\n"
            "- Sin asesoramiento financiero: no recomienda comprar, vender ni mantener.\n"
            "- Uso academico: prototipo de investigacion universitaria (TFM)."
        )


# ---------------------------------------------------------------------------
# Sidebar — solo navegacion y estado
# ---------------------------------------------------------------------------

with st.sidebar:
    st.title("LuzIA Finance")
    st.caption("Asistente financiero educativo")

    groq_label, groq_sev = _groq_status()
    {"success": st.success, "warning": st.warning}[groq_sev](groq_label)

    st.divider()
    st.page_link("app.py", label="Inicio")
    st.page_link("pages/manual_analysis.py", label="Analisis manual")
    st.page_link("pages/history.py", label="Mis analisis")
    st.page_link("pages/methodology.py", label="Metodologia y limitaciones")

    result_sb: AnalysisResult | None = st.session_state.analysis_result
    if result_sb is not None:
        st.divider()
        st.caption("Analisis activo")
        st.markdown(
            f"**{result_sb.asset.ticker}** — {_period_label(result_sb.period)}  \n"
            f"_{result_sb.asset.name}_  \n"
            f"_{result_sb.asset.sector}_"
        )
        risk_lbl_sb, _ = _risk_label(result_sb.metrics.volatility_annualized)
        confidence_map_sb = {"full": "Medio", "limited": "Bajo", "unknown": "Bajo"}
        conf_sb = confidence_map_sb.get(result_sb.asset.status.value, "Bajo")
        st.caption(
            f"Volatilidad: {result_sb.metrics.volatility_annualized:.1%} ({risk_lbl_sb.lower()})  \n"
            f"Confianza del informe: {conf_sb}"
        )

    st.divider()
    st.caption(
        "Corpus RAG: AAPL, MSFT, GOOGL, TSLA (documentos sinteticos academicos).  \n"
        "**No constituye asesoramiento financiero.**"
    )

# ---------------------------------------------------------------------------
# Area principal
# ---------------------------------------------------------------------------

render_hero(
    "LuzIA Finance",
    "Asistente educativo para el analisis financiero · No constituye asesoramiento financiero",
)

if st.session_state.analysis_error:
    st.error(st.session_state.analysis_error)
    st.session_state.analysis_error = None

st.markdown(
    "<div style='font-size:0.75rem;color:#64748B;text-transform:uppercase;"
    "letter-spacing:0.12em;font-weight:600;margin:0.25rem 0 0.75rem'>Asistente</div>",
    unsafe_allow_html=True,
)

result_main: AnalysisResult | None = st.session_state.analysis_result

# Mensaje de bienvenida si el historial esta vacio
if not st.session_state.chat_history and st.session_state.show_welcome:
    with st.chat_message("assistant"):
        st.markdown(_WELCOME)

# ---------------------------------------------------------------------------
# Historial del chat
# ---------------------------------------------------------------------------

for turn in st.session_state.chat_history:
    with st.chat_message(turn["role"]):
        msg_type = turn.get("type", "")
        if msg_type == "educational":
            st.caption("Respuesta educativa general")
        elif msg_type == "analysis_complete":
            st.caption("Analisis completado")
        elif msg_type == "active_report":
            st.caption("Basado en el informe activo")
        elif msg_type == "news":
            st.caption("Noticias externas (yfinance)")
        elif msg_type == "current_price":
            st.caption("Precio de cierre reciente (yfinance)")
        elif msg_type == "analysis_suggestion":
            st.caption("Identificando activo...")
        elif msg_type == "analysis_pending":
            st.caption("Lanzando analisis...")
        elif msg_type in ("rejection", "out_of_scope"):
            st.caption("Fuera del alcance")
        elif msg_type == "simulated_data":
            st.caption("Atencion: datos simulados")
        elif msg_type == "error":
            st.caption("Error")
        st.markdown(turn["content"])

# ---------------------------------------------------------------------------
# Ejecutar analisis automatico si esta programado
# ---------------------------------------------------------------------------

run_params = st.session_state.get("run_analysis_params")
if run_params:
    ticker_r = run_params["ticker"]
    period_r = run_params["period"]
    question_r = run_params["question"]

    with st.chat_message("assistant"):
        try:
            with st.status(
                f"Analizando {ticker_r} ({_period_label(period_r)})...",
                expanded=True,
            ) as _status:
                result_new = run_analysis(
                    ticker=ticker_r,
                    question=question_r,
                    period=period_r,
                    on_step=lambda msg: st.write(msg),
                )
            _status.update(
                label=f"Analisis de {ticker_r} completado.",
                state="complete",
                expanded=False,
            )
            st.session_state.analysis_result = result_new
            st.session_state.analysis_inputs = {
                "ticker": ticker_r,
                "period": period_r,
                "question": question_r,
            }
            completion_msg = (
                f"Analisis de **{result_new.asset.name} ({result_new.asset.ticker})** "
                f"completado para el periodo **{_period_label(period_r)}**. "
                f"Los resultados aparecen debajo. "
                f"Puedes preguntarme sobre el informe, las metricas o las evidencias documentales."
            )
            if result_new.metrics.simulated:
                completion_msg += (
                    f"\n\n**Aviso:** {result_new.asset.ticker} no fue identificado en las fuentes "
                    f"disponibles. Las metricas son simuladas y orientativas."
                )
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": completion_msg,
                    "type": "analysis_complete",
                }
            )
            logger.info("Auto-analysis completed: %s / %s", ticker_r, period_r)
        except OrchestratorError as exc:
            err_msg = str(exc)
            st.error(err_msg)
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": f"No pude completar el analisis: {err_msg}",
                    "type": "error",
                }
            )
        except Exception:
            logger.exception(
                "Unexpected error during auto-analysis: %s / %s", ticker_r, period_r
            )
            st.error("Error inesperado durante el analisis.")
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": "Error inesperado durante el analisis. Intenta de nuevo.",
                    "type": "error",
                }
            )
        finally:
            st.session_state.run_analysis_params = None

    st.rerun()

# ---------------------------------------------------------------------------
# Preguntas sugeridas
# ---------------------------------------------------------------------------

has_result = result_main is not None
suggested = _SUGGESTED_ACTIVE if has_result else _SUGGESTED_GENERAL
cols_sugg = st.columns(len(suggested))
for i, q in enumerate(suggested):
    if cols_sugg[i].button(q, key=f"sq_{i}", use_container_width=True):
        st.session_state.show_welcome = False
        st.session_state.chat_history.append({"role": "user", "content": q})
        intent_sq = route_intent(q, has_active_result=has_result)
        if intent_sq == "active_report" and result_main is not None:
            from luzia_finance.llm.chatbot import chat as _chat_report

            with st.spinner("Consultando el informe activo..."):
                resp_sq = _chat_report(
                    question=q,
                    history=st.session_state.chat_history[:-1],
                    result=result_main,
                )
            rtype_sq = "active_report"
        else:
            with st.spinner("Generando respuesta..."):
                resp_sq = chat_general(
                    question=q,
                    history=st.session_state.chat_history[:-1],
                    active_result=result_main,
                    intent=intent_sq,
                )
            rtype_sq = str(intent_sq)
        st.session_state.chat_history.append(
            {"role": "assistant", "content": resp_sq, "type": rtype_sq}
        )
        st.rerun()

# ---------------------------------------------------------------------------
# Panel de resultados del analisis activo
# ---------------------------------------------------------------------------

if result_main is not None:
    st.divider()
    st.markdown(
        "<div style='font-size:0.75rem;color:#64748B;text-transform:uppercase;"
        "letter-spacing:0.12em;font-weight:600;margin-bottom:0.75rem'>Panel de resultados</div>",
        unsafe_allow_html=True,
    )
    _render_active_analysis(result_main)

# ---------------------------------------------------------------------------
# Input del chat
# ---------------------------------------------------------------------------

user_input = st.chat_input("Escribe tu pregunta o 'Analiza [empresa] en [periodo]'...")

if user_input:
    st.session_state.show_welcome = False

    # --- Completar analisis pendiente si el usuario da el periodo ---
    awaiting = st.session_state.awaiting_period_for
    if awaiting is not None:
        detected_period = extract_period(user_input)
        if detected_period:
            ticker_aw = awaiting["ticker"]
            name_aw = awaiting["name"]
            original_msg = awaiting["question"]
            st.session_state.chat_history.append(
                {"role": "user", "content": user_input}
            )
            confirm_msg = (
                f"Lanzando analisis de **{name_aw} ({ticker_aw})** "
                f"para el periodo **{_period_label(detected_period)}**..."
            )
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": confirm_msg,
                    "type": "analysis_pending",
                }
            )
            st.session_state.run_analysis_params = {
                "ticker": ticker_aw,
                "period": detected_period,
                "question": original_msg,
            }
            st.session_state.awaiting_period_for = None
            st.rerun()
        else:
            # El usuario escribio otra cosa — cancelar pendiente, procesar normalmente
            st.session_state.awaiting_period_for = None

    # --- Procesamiento normal ---
    if (
        st.session_state.awaiting_period_for is None
        and not st.session_state.run_analysis_params
    ):
        intent: IntentType = route_intent(
            user_input, has_active_result=result_main is not None
        )
        detected_ticker = extract_ticker(user_input)
        detected_period = extract_period(user_input)
        logger.info(
            "Chat: intent=%s ticker=%s period=%s | %.60s",
            intent,
            detected_ticker,
            detected_period,
            user_input,
        )

        st.session_state.chat_history.append({"role": "user", "content": user_input})
        response: str
        response_type: str

        if intent == "company_analysis" and detected_ticker:
            if detected_period:
                # Lanzar analisis automaticamente en el siguiente ciclo
                confirm = (
                    f"Iniciando analisis de **{detected_ticker}** "
                    f"para el periodo **{_period_label(detected_period)}**..."
                )
                st.session_state.chat_history.append(
                    {
                        "role": "assistant",
                        "content": confirm,
                        "type": "analysis_pending",
                    }
                )
                st.session_state.run_analysis_params = {
                    "ticker": detected_ticker,
                    "period": detected_period,
                    "question": user_input,
                }
                st.rerun()

            else:
                # Falta el periodo — preguntar al usuario
                asset_info = resolve_ticker(detected_ticker)
                st.session_state.awaiting_period_for = {
                    "ticker": detected_ticker,
                    "name": asset_info.name,
                    "question": user_input,
                }
                response = (
                    f"He identificado **{asset_info.name} ({detected_ticker})**. "
                    f"Que periodo quieres analizar? "
                    f"Escribe el periodo directamente: **1m**, **6m**, **1y**, **5y**, **10y**, "
                    f"**25y**, **max** (historico completo), o cualquier numero de anos o meses."
                )
                response_type = "analysis_suggestion"
                st.session_state.chat_history.append(
                    {"role": "assistant", "content": response, "type": response_type}
                )
                st.rerun()

        elif intent == "news" and detected_ticker:
            response = (
                f"Puedes ver las noticias recientes de **{detected_ticker}** en la pestana "
                f"**Noticias recientes** del panel de resultados que aparece debajo. "
                f"Si aun no has analizado ese activo, escribe: "
                f"**'Analiza {detected_ticker} en 1y'** para lanzar el analisis completo."
            )
            response_type = "news"
            st.session_state.chat_history.append(
                {"role": "assistant", "content": response, "type": response_type}
            )
            st.rerun()

        elif intent == "current_price":
            ticker_cp = detected_ticker or (
                result_main.asset.ticker if result_main else None
            )
            if ticker_cp:
                response = _get_current_price_response(ticker_cp)
            else:
                response = (
                    "No he podido identificar el activo. "
                    "Escribe el ticker directamente: **'precio actual de AAPL'** "
                    "o **'cuanto vale TSLA ahora'**."
                )
            response_type = "current_price"
            st.session_state.chat_history.append(
                {"role": "assistant", "content": response, "type": response_type}
            )
            st.rerun()

        elif intent in ("recommendation", "price_prediction", "out_of_scope"):
            with st.spinner("Generando respuesta..."):
                response = chat_general(
                    question=user_input,
                    history=st.session_state.chat_history[:-1],
                    active_result=result_main,
                    intent=intent,
                )
            response_type = "rejection"
            st.session_state.chat_history.append(
                {"role": "assistant", "content": response, "type": response_type}
            )
            st.rerun()

        elif intent == "active_report" and result_main is not None:
            from luzia_finance.llm.chatbot import chat as _chat_report_main

            with st.spinner("Consultando el informe activo..."):
                response = _chat_report_main(
                    question=user_input,
                    history=st.session_state.chat_history[:-1],
                    result=result_main,
                )
            response_type = "active_report"
            if result_main.metrics.simulated:
                response_type = "simulated_data"
            st.session_state.chat_history.append(
                {"role": "assistant", "content": response, "type": response_type}
            )
            st.rerun()

        else:
            with st.spinner("Generando respuesta..."):
                response = chat_general(
                    question=user_input,
                    history=st.session_state.chat_history[:-1],
                    active_result=result_main,
                    intent=intent,
                )
            response_type = "educational"
            st.session_state.chat_history.append(
                {"role": "assistant", "content": response, "type": response_type}
            )
            st.rerun()

# Boton de limpiar conversacion
if st.session_state.chat_history:
    if st.button("Limpiar conversacion", key="clear_chat"):
        st.session_state.chat_history = []
        st.session_state.show_welcome = True
        st.session_state.awaiting_period_for = None
        st.rerun()
