"""LuzIA Finance — Inicio: asistente financiero conversacional."""

import logging

import streamlit as st

from luzia_finance.agents.conversation_agent import ConversationState, handle_turn
from luzia_finance.agents.conversation_core import (
    ConversationContext,
    is_chart_request,
    is_explanation_request,
    is_risk_question,
    resolve_conversation_references,
)
from luzia_finance.agents.metric_explainer import explain_metric, metric_key_from_type
from luzia_finance.agents.risk_answer import (
    summarize_metric_comparison,
    summarize_risks_comparison,
    summarize_risks_single,
)
from luzia_finance.core.analysis_result import AnalysisResult
from luzia_finance.core.orchestrator import OrchestratorError, run_analysis
from luzia_finance.core.resolver import resolve_ticker
from luzia_finance.llm.general_chat import chat_general
from luzia_finance.llm.intent_router import (
    IntentType,
    extract_chart_types,
    extract_period,
    extract_ticker,
    is_analysis_without_asset,
    route_intent,
)
from luzia_finance.ui.artifact_renderer import render_artifact
from luzia_finance.ui.chart_flow import process_chart_only_turn
from luzia_finance.ui.chat_handlers import handle_current_price
from luzia_finance.ui.common import period_label
from luzia_finance.ui.comparison_flow import (
    TOOL_PROGRESS_LABELS,
    join_tickers,
    process_comparison_turn,
)
from luzia_finance.ui.overview_flow import (
    TOOL_PROGRESS_LABELS as OV_PROGRESS_LABELS,
)
from luzia_finance.ui.overview_flow import (
    process_overview_turn,
)
from luzia_finance.ui.screener_flow import (
    TOOL_PROGRESS_LABELS as SC_PROGRESS_LABELS,
)
from luzia_finance.ui.screener_flow import (
    process_screener_turn,
)
from luzia_finance.utils.ui_styles import render_hero

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_SUGGESTED_GENERAL = [
    "¿Qué diferencia hay entre volatilidad y drawdown?",
    "¿Qué es el VaR?",
    "¿Cómo funciona un ETF?",
    "¿Qué riesgos tiene una empresa tecnológica?",
]

_SUGGESTED_ACTIVE = [
    "Resúmelo en 3 puntos",
    "¿Por qué el riesgo se considera alto?",
    "¿Cuáles son las limitaciones del análisis?",
    "¿Qué evidencias documentales hay?",
]

_WELCOME = (
    "Soy **LuzIA Finance**, asistente educativo para el análisis financiero.  \n\n"
    "Puedo ayudarte a:  \n"
    "- Analizar empresas cotizadas: métricas de riesgo, gráficos interactivos y evidencias documentales  \n"
    "- Comparar activos: base 100, drawdown comparado, volatilidad móvil  \n"
    "- Explorar materias primas (oro, plata, petróleo WTI/Brent, gas natural, cobre) y ETFs proxy indexados (SPY, VOO, QQQ, VT...)  \n"
    "- Ver la situación actual de un activo: precio reciente y noticias  \n"
    "- Explicar conceptos como VaR, drawdown, volatilidad o beta  \n\n"
    "Para empezar escribe, por ejemplo:  \n"
    "**Analiza Apple en 2 años** — o — **Compara oro y plata en 5 años** — o — **¿Cómo va el petróleo?**"
)


# ---------------------------------------------------------------------------
# Helper: construir artefactos
# ---------------------------------------------------------------------------


def _make_artifact(atype: str, payload, title: str) -> dict:
    """Crea un dict de artefacto para adjuntar a un mensaje del historial."""
    return {
        "artifact_type": atype,
        "payload": payload,
        "title": title,
        "collapsible": True,
        "expanded_by_default": True,
    }


# ---------------------------------------------------------------------------
# Sidebar especifico de la home
# ---------------------------------------------------------------------------


def _active_context_line() -> str | None:
    """Resumen compacto del contexto activo para la barra lateral."""
    view = st.session_state.get("active_view", "analysis")
    if view == "comparison" and st.session_state.get("comparison_result") is not None:
        tickers = [a.ticker for a in st.session_state.comparison_result.assets]
        period = st.session_state.get("comparison_period") or ""
        return (
            f"{join_tickers(tickers)} · {period_label(period)}"
            if period
            else join_tickers(tickers)
        )
    if view == "overview" and st.session_state.get("overview_result") is not None:
        ov = st.session_state.overview_result
        return f"{ov.ticker} · {period_label(st.session_state.get('overview_period') or ov.period)}"
    if view == "screener" and st.session_state.get("screener_result") is not None:
        sc = st.session_state.screener_result
        return f"{sc.universe_name} · {period_label(sc.requested_period)}"
    result_sb: AnalysisResult | None = st.session_state.get("analysis_result")
    if result_sb is not None:
        return f"{result_sb.asset.ticker} · {period_label(result_sb.period)}"
    return None


def _active_conversation_context() -> ConversationContext:
    """Deriva los activos/periodo activos para resolver referencias conversacionales."""
    view = st.session_state.get("active_view", "analysis")
    if view == "comparison" and st.session_state.get("comparison_result") is not None:
        assets = [a.ticker for a in st.session_state.comparison_result.assets]
        return ConversationContext(
            active_view="comparison",
            active_assets=assets,
            active_period=st.session_state.get("comparison_period"),
        )
    if view == "overview" and st.session_state.get("overview_result") is not None:
        ov = st.session_state.overview_result
        return ConversationContext(
            active_view="overview",
            active_assets=[ov.ticker],
            active_period=st.session_state.get("overview_period") or ov.period,
        )
    if view == "chart" and st.session_state.get("chart_only_result") is not None:
        _co = st.session_state.chart_only_result
        return ConversationContext(
            active_view="chart",
            active_assets=[_co.ticker] if _co.ticker else [],
            active_period=_co.period,
        )
    result_ctx: AnalysisResult | None = st.session_state.get("analysis_result")
    if result_ctx is not None:
        return ConversationContext(
            active_view="analysis",
            active_assets=[result_ctx.asset.ticker],
            active_period=result_ctx.period,
        )
    return ConversationContext()


_ctx_line = _active_context_line()
if _ctx_line:
    with st.sidebar:
        st.divider()
        st.caption(f"Contexto activo: {_ctx_line}")

# ---------------------------------------------------------------------------
# Area principal
# ---------------------------------------------------------------------------

render_hero(
    "LuzIA Finance",
    "Asistente educativo para el análisis financiero",
)

if st.session_state.get("analysis_error"):
    st.error(st.session_state.analysis_error)
    st.session_state.analysis_error = None

st.markdown(
    "<div style='font-size:0.75rem;color:#64748B;text-transform:uppercase;"
    "letter-spacing:0.12em;font-weight:600;margin:0.25rem 0 0.75rem'>Asistente</div>",
    unsafe_allow_html=True,
)

result_main: AnalysisResult | None = st.session_state.get("analysis_result")

if not st.session_state.get("chat_history") and st.session_state.get(
    "show_welcome", True
):
    with st.chat_message("assistant"):
        st.markdown(_WELCOME)

# ---------------------------------------------------------------------------
# Historial del chat (timeline cronologico con artefactos inline)
# ---------------------------------------------------------------------------

_FEEDBACK_CAPTIONS = {
    "educational": "Respuesta educativa",
    "analysis_complete": "Análisis individual",
    "active_report": "Basado en el informe activo",
    "news": "Noticias externas (yfinance)",
    "market_overview": "Overview de mercado",
    "current_price": "Precio de cierre reciente (yfinance)",
    "company_comparison": "Comparación de activos",
    "screener": "Screener educativo",
    "analysis_suggestion": "Identificando activo...",
    "analysis_pending": "Lanzando análisis...",
    "rejection": "Fuera del alcance",
    "out_of_scope": "Fuera del alcance",
    "simulated_data": "Atención: datos simulados",
    "error": "Error",
}

# Tipos de mensaje sustantivos que admiten feedback del usuario.
_FEEDBACK_ELIGIBLE = {
    "educational",
    "analysis_complete",
    "active_report",
    "news",
    "market_overview",
    "current_price",
    "company_comparison",
    "screener",
}


# Motivos rapidos para el feedback negativo.
_FEEDBACK_REASONS = [
    "No respondió a mi pregunta.",
    "La explicación era poco clara.",
    "Faltaban fuentes.",
    "Los datos parecían incorrectos.",
    "La respuesta era demasiado larga.",
    "La respuesta era demasiado corta.",
    "Otro motivo.",
]


def _record_feedback(
    msg_key: str,
    rating: str,
    msg_type: str,
    excerpt: str,
    reason: str = "",
    comment: str = "",
) -> None:
    try:
        from luzia_finance.feedback.store import get_store

        get_store().set_vote(
            msg_key,
            rating,
            message_type=msg_type,
            message_excerpt=excerpt,
            reason=reason,
            comment=comment,
        )
    except Exception:
        logger.warning("No se pudo guardar el feedback", exc_info=True)


def _render_feedback_widget(idx: int, msg_type: str, content: str) -> None:
    """Widget de feedback: Util/No util, motivos, comentario y confirmacion.

    No bloquea el chat: el voto se puede cambiar y el formulario de motivos solo
    aparece tras pulsar 'No util'.
    """
    msg_key = f"turn_{idx}"
    votes = st.session_state.setdefault("_feedback_votes", {})
    dislike_open = st.session_state.setdefault("_feedback_dislike_open", set())

    st.caption("¿Te ha resultado útil esta respuesta?")
    fb_cols = st.columns([1, 1, 6])
    if fb_cols[0].button("Útil", key=f"fb_up_{idx}"):
        _record_feedback(msg_key, "like", msg_type, content)
        votes[idx] = "like"
        dislike_open.discard(idx)
        st.rerun()
    if fb_cols[1].button("No útil", key=f"fb_down_{idx}"):
        votes[idx] = "dislike"
        dislike_open.add(idx)
        st.rerun()

    if idx in dislike_open:
        with st.form(key=f"fb_form_{idx}"):
            st.markdown("¿Qué podríamos mejorar?")
            reason = st.radio(
                "Motivo",
                _FEEDBACK_REASONS,
                key=f"fb_reason_{idx}",
                label_visibility="collapsed",
            )
            comment = st.text_area(
                "Comentario (opcional)", key=f"fb_comment_{idx}", height=80
            )
            if st.form_submit_button("Enviar"):
                _record_feedback(msg_key, "dislike", msg_type, content, reason, comment)
                votes[idx] = "dislike"
                dislike_open.discard(idx)
                st.rerun()

    if idx in votes and idx not in dislike_open:
        st.caption("Gracias. Tu feedback se ha registrado.")


# Indice del ultimo mensaje con artefactos (determina cual se expande).
_chat_hist = st.session_state.get("chat_history", [])
_last_artifact_idx = -1
for _scan_i, _scan_t in enumerate(_chat_hist):
    if _scan_t.get("artifacts"):
        _last_artifact_idx = _scan_i

for _idx, turn in enumerate(_chat_hist):
    with st.chat_message(turn["role"]):
        msg_type = turn.get("type", "")
        cap = _FEEDBACK_CAPTIONS.get(msg_type)
        if cap and turn["role"] == "assistant":
            st.markdown(
                f"<span class='luzia-badge'>{cap}</span>", unsafe_allow_html=True
            )
        elif cap:
            st.caption(cap)
        st.markdown(turn["content"])
        if turn["role"] == "assistant" and msg_type in _FEEDBACK_ELIGIBLE:
            _render_feedback_widget(_idx, msg_type, turn["content"])

    # Artefactos inline: fuera del chat_message para ocupar ancho completo.
    # El ultimo artefacto se renderiza completo; los anteriores como resumen
    # estatico colapsado (sin widgets interactivos, sin conflictos de key).
    for artifact in turn.get("artifacts", []):
        render_artifact(artifact, is_latest=(_idx == _last_artifact_idx))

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
                f"Analizando {ticker_r} ({period_label(period_r)})...",
                expanded=True,
            ) as _status:
                result_new = run_analysis(
                    ticker=ticker_r,
                    question=question_r,
                    period=period_r,
                    on_step=lambda msg: st.write(msg),
                )
            _status.update(
                label=f"Análisis de {ticker_r} completado.",
                state="complete",
                expanded=False,
            )
            st.session_state.analysis_result = result_new
            st.session_state.active_view = "analysis"
            st.session_state.analysis_inputs = {
                "ticker": ticker_r,
                "period": period_r,
                "question": question_r,
            }
            completion_msg = (
                f"Análisis de **{result_new.asset.name} ({result_new.asset.ticker})** "
                f"completado para el periodo **{period_label(period_r)}**. "
                f"Puedes preguntarme sobre el informe, las métricas o las evidencias documentales."
            )
            if result_new.metrics.simulated:
                completion_msg += (
                    f"\n\n**Aviso:** {result_new.asset.ticker} no fue identificado en las fuentes "
                    f"disponibles. Las métricas son simuladas y orientativas."
                )
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": completion_msg,
                    "type": "analysis_complete",
                    "artifacts": [
                        _make_artifact(
                            "analysis",
                            result_new,
                            f"Análisis: {result_new.asset.name} ({result_new.asset.ticker}) · {period_label(period_r)}",
                        )
                    ],
                }
            )
            logger.info("Auto-analysis completed: %s / %s", ticker_r, period_r)
        except OrchestratorError as exc:
            err_msg = str(exc)
            st.error(err_msg)
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": f"No pude completar el análisis: {err_msg}",
                    "type": "error",
                    "artifacts": [],
                }
            )
        except Exception:
            logger.exception(
                "Unexpected error during auto-analysis: %s / %s", ticker_r, period_r
            )
            st.error("Error inesperado durante el análisis.")
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": "Error inesperado durante el análisis. Intenta de nuevo.",
                    "type": "error",
                    "artifacts": [],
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
            {"role": "assistant", "content": resp_sq, "type": rtype_sq, "artifacts": []}
        )
        st.rerun()

# ---------------------------------------------------------------------------
# Cambio de periodo del overview desde el selector del panel
# ---------------------------------------------------------------------------

_ov_period_req = st.session_state.get("overview_period_request")
if _ov_period_req and st.session_state.get("overview_result") is not None:
    st.session_state.overview_period_request = None
    with st.status(f"Actualizando gráfico a {_ov_period_req}...", expanded=True):
        _ov_turn = process_overview_turn(
            f"muestrame en {_ov_period_req}",
            has_active_result=result_main is not None,
            has_active_comparison=False,
            active_overview_result=st.session_state.get("overview_result"),
            overview_ticker=st.session_state.get("overview_ticker"),
            overview_period=st.session_state.get("overview_period"),
            on_progress=lambda ev: (
                st.write(OV_PROGRESS_LABELS.get(ev.tool_name, ev.message))
                if ev.status == "running"
                else None
            ),
        )
    if (
        _ov_turn is not None
        and _ov_turn.overview_result is not None
        and not _ov_turn.is_error
    ):
        st.session_state.overview_result = _ov_turn.overview_result
        st.session_state.overview_period = _ov_turn.period
        # Actualizar el payload del ultimo artefacto de overview en el historial.
        for _msg in reversed(st.session_state.chat_history):
            for _art in _msg.get("artifacts", []):
                if _art["artifact_type"] == "overview":
                    _art["payload"] = _ov_turn.overview_result
                    _art["title"] = (
                        f"Situación: {_ov_turn.ticker} · {period_label(_ov_period_req)}"
                    )
                    break
            else:
                continue
            break
    st.rerun()

# ---------------------------------------------------------------------------
# Input del chat
# ---------------------------------------------------------------------------

user_input = st.chat_input(
    "Pregunta por una empresa, ETF, materia prima o concepto financiero..."
)

if user_input:
    st.session_state.show_welcome = False

    awaiting = st.session_state.get("awaiting_period_for")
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
                f"Lanzando análisis de **{name_aw} ({ticker_aw})** "
                f"para el periodo **{period_label(detected_period)}**..."
            )
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": confirm_msg,
                    "type": "analysis_pending",
                    "artifacts": [],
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
            st.session_state.awaiting_period_for = None

    # Dispatch conversacional: resuelve referencias ("lo", "ambas", "compáralo",
    # "los riesgos de") usando el contexto activo y responde con la profundidad
    # minima (riesgos, grafico unico o comparacion pronominal) sin lanzar un
    # informe completo ni volver a pedir activos o periodo.
    _conv_handled = False
    if st.session_state.get("awaiting_period_for") is None and not st.session_state.get(
        "run_analysis_params"
    ):
        # Explicacion de la ultima metrica mencionada ("¿Qué significa?", "Explícamelo"...).
        _last_metric = st.session_state.get("last_metric")
        if is_explanation_request(user_input) and _last_metric:
            _conv_handled = True
            st.session_state.chat_history.append(
                {"role": "user", "content": user_input}
            )
            _mk = metric_key_from_type(_last_metric)
            _comp_res_expl = st.session_state.get("comparison_result")
            _comp_vals: list[tuple[str, str, float]] | None = None
            if _comp_res_expl is not None:
                _attr_map = {
                    "volatility": "annualized_volatility_pct",
                    "return": "total_return_pct",
                    "drawdown": "max_drawdown_pct",
                }
                _attr = _attr_map.get(_last_metric)
                if _attr:
                    _comp_vals = [
                        (a.ticker, a.name, getattr(a, _attr))
                        for a in _comp_res_expl.assets
                    ]
            _resp = explain_metric(_mk, comparison_values=_comp_vals)
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": _resp,
                    "type": "educational",
                    "artifacts": [],
                }
            )
            st.rerun()

        _ref = resolve_conversation_references(
            user_input, _active_conversation_context()
        )

        # Peticion de grafico nueva (sin contexto previo): "una grafica de barras de Tesla".
        if (
            _ref is None
            and is_chart_request(user_input)
            and extract_ticker(user_input) is not None
        ):
            _conv_handled = True
            _ct = extract_ticker(user_input)
            _cp = extract_period(user_input) or "1y"
            st.session_state.chat_history.append(
                {"role": "user", "content": user_input}
            )
            with st.spinner(f"Generando gráfico de {_ct}..."):
                _chart_turn = process_chart_only_turn(
                    _ct, _cp, extract_chart_types(user_input)
                )
            _chart_artifacts = []
            if not _chart_turn.is_error and _chart_turn.figure is not None:
                st.session_state.chart_only_result = _chart_turn
                st.session_state.active_view = "chart"
                _chart_artifacts = [
                    _make_artifact(
                        "chart",
                        _chart_turn,
                        _chart_turn.title or f"Gráfico: {_ct}",
                    )
                ]
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": _chart_turn.response,
                    "type": "market_overview",
                    "artifacts": _chart_artifacts,
                }
            )
            st.rerun()

        # Pregunta de riesgos nueva (sin contexto previo) sobre un activo concreto.
        _lower_in = user_input.lower()
        _is_explicit_analysis = any(
            w in _lower_in for w in ("analiza", "analisis", "análisis", "informe")
        )
        if (
            not _conv_handled
            and _ref is None
            and not _is_explicit_analysis
            and is_chart_request(user_input) is False
            and is_risk_question(user_input)
            and extract_ticker(user_input) is not None
        ):
            _conv_handled = True
            _rt = extract_ticker(user_input)
            _period_r = extract_period(user_input) or "1y"
            st.session_state.chat_history.append(
                {"role": "user", "content": user_input}
            )
            try:
                with st.spinner(f"Calculando riesgos de {_rt}..."):
                    _res_new = run_analysis(
                        ticker=_rt, question=f"riesgos de {_rt}", period=_period_r
                    )
                _resp = summarize_risks_single(
                    _rt,
                    _res_new.asset.name,
                    _res_new.metrics,
                    _res_new.period,
                    has_sec=_res_new.sec_source in ("official", "cached"),
                )
            except Exception:
                logger.exception("Error calculando riesgos de %s", _rt)
                _resp = f"No pude calcular los riesgos de {_rt} en este momento."
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": _resp,
                    "type": "active_report",
                    "artifacts": [],
                }
            )
            st.rerun()

        if _ref is not None and _ref.intent == "compare_risks":
            _conv_handled = True
            st.session_state.chat_history.append(
                {"role": "user", "content": user_input}
            )
            _comp_res = st.session_state.get("comparison_result")
            if _comp_res is not None:
                _resp = summarize_risks_comparison(_comp_res)
                _rtype = "company_comparison"
                st.session_state.last_metric = "risk_summary"
            else:
                _resp = (
                    "Para comparar riesgos necesito una comparación activa. "
                    "Indica los activos, por ejemplo: compara Tesla y Microsoft en 1 año."
                )
                _rtype = "company_comparison"
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": _resp,
                    "type": _rtype,
                    "artifacts": [],
                }
            )
            st.rerun()

        elif _ref is not None and _ref.intent == "metric_from_comparison":
            _conv_handled = True
            st.session_state.chat_history.append(
                {"role": "user", "content": user_input}
            )
            _comp_res = st.session_state.get("comparison_result")
            if _comp_res is not None:
                _metric_type = _ref.chart_types[0] if _ref.chart_types else "volatility"
                _resp = summarize_metric_comparison(_comp_res, _metric_type)
                _rtype = "company_comparison"
                st.session_state.last_metric = _metric_type
            else:
                _resp = (
                    "Para responder necesito una comparación activa. "
                    "Indica los activos, por ejemplo: compara Tesla y Microsoft en 1 año."
                )
                _rtype = "company_comparison"
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": _resp,
                    "type": _rtype,
                    "artifacts": [],
                }
            )
            st.rerun()

        elif _ref is not None and _ref.intent == "risk_question":
            _conv_handled = True
            st.session_state.chat_history.append(
                {"role": "user", "content": user_input}
            )
            _rt = _ref.assets[0]
            _result_r: AnalysisResult | None = st.session_state.get("analysis_result")
            if _result_r is not None and _result_r.asset.ticker == _rt:
                _resp = summarize_risks_single(
                    _rt,
                    _result_r.asset.name,
                    _result_r.metrics,
                    _result_r.period,
                    has_sec=_result_r.sec_source in ("official", "cached"),
                )
            else:
                _period_r = _ref.period or "1y"
                try:
                    with st.spinner(f"Calculando riesgos de {_rt}..."):
                        _res_new = run_analysis(
                            ticker=_rt,
                            question=f"riesgos de {_rt}",
                            period=_period_r,
                        )
                    _resp = summarize_risks_single(
                        _rt,
                        _res_new.asset.name,
                        _res_new.metrics,
                        _res_new.period,
                        has_sec=_res_new.sec_source in ("official", "cached"),
                    )
                except Exception:
                    logger.exception("Error calculando riesgos de %s", _rt)
                    _resp = f"No pude calcular los riesgos de {_rt} en este momento."
            st.session_state.last_metric = "risk_summary"
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": _resp,
                    "type": "active_report",
                    "artifacts": [],
                }
            )
            st.rerun()

        elif _ref is not None and _ref.intent == "chart_request":
            _conv_handled = True
            st.session_state.chat_history.append(
                {"role": "user", "content": user_input}
            )
            _ct = _ref.assets[0]
            _cp = _ref.period or "1y"
            with st.spinner(f"Generando gráfico de {_ct}..."):
                _chart_turn = process_chart_only_turn(_ct, _cp, _ref.chart_types)
            _chart_artifacts = []
            if not _chart_turn.is_error and _chart_turn.figure is not None:
                st.session_state.chart_only_result = _chart_turn
                st.session_state.active_view = "chart"
                _chart_artifacts = [
                    _make_artifact(
                        "chart",
                        _chart_turn,
                        _chart_turn.title or f"Gráfico: {_ct}",
                    )
                ]
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": _chart_turn.response,
                    "type": "market_overview",
                    "artifacts": _chart_artifacts,
                }
            )
            st.rerun()

        elif _ref is not None and _ref.intent == "company_comparison":
            _conv_handled = True
            st.session_state.chat_history.append(
                {"role": "user", "content": user_input}
            )
            _synth = f"compara {' y '.join(_ref.assets)} en {_ref.period or '1y'}"
            with st.status("Comparando activos...", expanded=True) as _cstatus:
                _comp = process_comparison_turn(
                    _synth,
                    has_active_result=result_main is not None,
                    active_comparison_result=None,
                    assets=[],
                    period=None,
                    chart_types=[],
                    on_progress=lambda ev: (
                        st.write(TOOL_PROGRESS_LABELS.get(ev.tool_name, ev.message))
                        if ev.status == "running"
                        else None
                    ),
                )
                _cstatus.update(
                    label="Comparación completada."
                    if (_comp and not _comp.is_error)
                    else "Error en la comparación.",
                    state="complete" if (_comp and not _comp.is_error) else "error",
                    expanded=False,
                )
            if (
                _comp is not None
                and _comp.comparison_result is not None
                and not _comp.is_error
            ):
                st.session_state.comparison_result = _comp.comparison_result
                st.session_state.active_view = "comparison"
                st.session_state.comparison_assets = _comp.assets
                st.session_state.comparison_period = _comp.period
                st.session_state.comparison_chart_types = _comp.chart_types
                _resp = _comp.response
                _rtype = "company_comparison"
                _ref_comp_artifacts = [
                    _make_artifact(
                        "comparison",
                        _comp.comparison_result,
                        f"Comparación: {' vs '.join(a.ticker for a in _comp.comparison_result.assets)}"
                        f" · {period_label(_comp.period or '')}",
                    )
                ]
            else:
                _resp = (
                    _comp.response
                    if _comp is not None
                    else "No pude completar la comparación."
                )
                _rtype = "error"
                _ref_comp_artifacts = []
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": _resp,
                    "type": _rtype,
                    "artifacts": _ref_comp_artifacts,
                }
            )
            st.rerun()

        elif _ref is not None and _ref.intent == "company_analysis":
            # Informe completo explicito de un activo del contexto.
            _conv_handled = True
            _at = _ref.assets[0]
            _ap = _ref.period or "1y"
            st.session_state.chat_history.append(
                {"role": "user", "content": user_input}
            )
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": (
                        f"Generando el informe completo de **{_at}** "
                        f"para el periodo **{period_label(_ap)}**..."
                    ),
                    "type": "analysis_pending",
                    "artifacts": [],
                }
            )
            st.session_state.run_analysis_params = {
                "ticker": _at,
                "period": _ap,
                "question": user_input,
            }
            st.rerun()

    # Turno de comparacion (nueva o seguimiento incremental): se intenta antes
    # del enrutado normal, porque seguimientos como "Anade Nvidia" no contienen
    # palabras clave de comparacion.
    _comp_handled = False
    if st.session_state.get("awaiting_period_for") is None and not st.session_state.get(
        "run_analysis_params"
    ):
        _active_comp_for_ctx = (
            st.session_state.get("comparison_result")
            if st.session_state.get("active_view") == "comparison"
            else None
        )
        _awaiting_comp = st.session_state.get("awaiting_comparison_assets", [])
        _ctx_state = ConversationState(
            has_active_result=result_main is not None,
            has_active_comparison=_active_comp_for_ctx is not None,
            comparison_assets=st.session_state.get("comparison_assets", []),
            comparison_period=st.session_state.get("comparison_period"),
            comparison_chart_types=st.session_state.get("comparison_chart_types", []),
            awaiting_comparison_assets=_awaiting_comp,
        )
        _preview = handle_turn(user_input, _ctx_state)
        if _preview.plan.intent == "company_comparison":
            _comp_handled = True
            st.session_state.chat_history.append(
                {"role": "user", "content": user_input}
            )
            _tool_names = {t.name for t in _preview.plan.tools}
            _needs_data = bool(_preview.plan.tools) and _tool_names != {"render_charts"}

            def _run_comp():
                return process_comparison_turn(
                    user_input,
                    has_active_result=result_main is not None,
                    active_comparison_result=_active_comp_for_ctx,
                    assets=st.session_state.get("comparison_assets", []),
                    period=st.session_state.get("comparison_period"),
                    chart_types=st.session_state.get("comparison_chart_types", []),
                    awaiting_comparison_assets=st.session_state.get(
                        "awaiting_comparison_assets", []
                    ),
                    on_progress=lambda ev: (
                        st.write(TOOL_PROGRESS_LABELS.get(ev.tool_name, ev.message))
                        if ev.status == "running"
                        else None
                    ),
                )

            if _needs_data:
                with st.status("Comparando activos...", expanded=True) as _cstatus:
                    turn = _run_comp()
                    _cstatus.update(
                        label="Comparación completada."
                        if not turn.is_error
                        else "Error en la comparación.",
                        state="complete" if not turn.is_error else "error",
                        expanded=False,
                    )
            else:
                turn = _run_comp()

            _comp_turn_artifacts = []
            if turn.comparison_result is not None and not turn.is_error:
                st.session_state.comparison_result = turn.comparison_result
                st.session_state.active_view = "comparison"
                st.session_state.comparison_assets = turn.assets
                st.session_state.comparison_period = turn.period
                st.session_state.comparison_chart_types = turn.chart_types
                _tickers_str = " vs ".join(
                    a.ticker for a in turn.comparison_result.assets
                )
                _comp_turn_artifacts = [
                    _make_artifact(
                        "comparison",
                        turn.comparison_result,
                        f"Comparación: {_tickers_str} · {period_label(turn.period or '')}",
                    )
                ]
            st.session_state.awaiting_comparison_assets = (
                turn.awaiting_comparison_assets
            )
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": turn.response,
                    "type": turn.response_type,
                    "artifacts": _comp_turn_artifacts,
                }
            )
            st.rerun()

    # Turno de overview de mercado (nuevo o seguimiento incremental).
    _ov_handled = False
    if (
        not _comp_handled
        and st.session_state.get("awaiting_period_for") is None
        and not st.session_state.get("run_analysis_params")
    ):
        _active_ov_for_ctx = (
            st.session_state.get("overview_result")
            if st.session_state.get("active_view") == "overview"
            else None
        )
        _ov_turn = process_overview_turn(
            user_input,
            has_active_result=result_main is not None,
            has_active_comparison=(
                st.session_state.get("active_view") == "comparison"
                and st.session_state.get("comparison_result") is not None
            ),
            active_overview_result=_active_ov_for_ctx,
            overview_ticker=st.session_state.get("overview_ticker"),
            overview_period=st.session_state.get("overview_period"),
            on_progress=lambda ev: (
                st.write(OV_PROGRESS_LABELS.get(ev.tool_name, ev.message))
                if ev.status == "running"
                else None
            ),
        )
        if _ov_turn is not None:
            _ov_handled = True
            st.session_state.chat_history.append(
                {"role": "user", "content": user_input}
            )
            _ov_artifacts = []
            if _ov_turn.overview_result is not None and not _ov_turn.is_error:
                if not _ov_turn.news_only:
                    st.session_state.overview_result = _ov_turn.overview_result
                    st.session_state.active_view = "overview"
                    st.session_state.overview_ticker = _ov_turn.ticker
                    st.session_state.overview_period = _ov_turn.period
                    _ov_artifacts = [
                        _make_artifact(
                            "overview",
                            _ov_turn.overview_result,
                            f"Situación: {_ov_turn.ticker} · {period_label(_ov_turn.period or '')}",
                        )
                    ]
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": _ov_turn.response,
                    "type": _ov_turn.response_type,
                    "artifacts": _ov_artifacts,
                }
            )
            st.rerun()

    # Turno de screener educativo (nuevo, seguimiento o oferta ante peticion de inversion).
    _sc_handled = False
    if (
        not _comp_handled
        and not _ov_handled
        and st.session_state.get("awaiting_period_for") is None
        and not st.session_state.get("run_analysis_params")
    ):
        _active_sc_for_ctx = (
            st.session_state.get("screener_result")
            if st.session_state.get("active_view") == "screener"
            else None
        )
        _sc_turn = process_screener_turn(
            user_input,
            has_active_result=result_main is not None,
            has_active_comparison=st.session_state.get("active_view") == "comparison",
            has_active_overview=st.session_state.get("active_view") == "overview",
            active_screener_result=_active_sc_for_ctx,
            universe=st.session_state.get("screener_universe"),
            criterion=st.session_state.get("screener_criterion"),
            period=st.session_state.get("screener_period"),
            top_n=st.session_state.get("screener_top_n", 5),
            on_progress=lambda ev: (
                st.write(SC_PROGRESS_LABELS.get(ev.tool_name, ev.message))
                if ev.status == "running"
                else None
            ),
        )
        if _sc_turn is not None:
            _sc_handled = True
            st.session_state.chat_history.append(
                {"role": "user", "content": user_input}
            )
            if _sc_turn.switch_to_comparison and len(_sc_turn.compare_tickers) >= 2:
                _msg = (
                    f"compara {' y '.join(_sc_turn.compare_tickers)} "
                    f"en {_sc_turn.compare_period}"
                )
                with st.status("Comparando los primeros activos...", expanded=True):
                    _comp = process_comparison_turn(
                        _msg,
                        has_active_result=result_main is not None,
                        active_comparison_result=None,
                        assets=[],
                        period=None,
                        chart_types=[],
                    )
                _sc_switch_artifacts = []
                if (
                    _comp is not None
                    and _comp.comparison_result is not None
                    and not _comp.is_error
                ):
                    st.session_state.comparison_result = _comp.comparison_result
                    st.session_state.active_view = "comparison"
                    st.session_state.comparison_assets = _comp.assets
                    st.session_state.comparison_period = _comp.period
                    st.session_state.comparison_chart_types = _comp.chart_types
                    _resp = _comp.response
                    _rtype = "company_comparison"
                    _sc_switch_artifacts = [
                        _make_artifact(
                            "comparison",
                            _comp.comparison_result,
                            f"Comparación: {' vs '.join(a.ticker for a in _comp.comparison_result.assets)}"
                            f" · {period_label(_comp.period or '')}",
                        )
                    ]
                else:
                    _resp = _sc_turn.response
                    _rtype = "error"
                st.session_state.chat_history.append(
                    {
                        "role": "assistant",
                        "content": _resp,
                        "type": _rtype,
                        "artifacts": _sc_switch_artifacts,
                    }
                )
                st.rerun()
            _sc_artifacts = []
            if (
                _sc_turn.screener_result is not None
                and not _sc_turn.is_error
                and _sc_turn.ran_tools
            ):
                st.session_state.screener_result = _sc_turn.screener_result
                st.session_state.active_view = "screener"
                st.session_state.screener_universe = _sc_turn.universe
                st.session_state.screener_criterion = _sc_turn.criterion
                st.session_state.screener_period = _sc_turn.period
                st.session_state.screener_top_n = _sc_turn.top_n
                _sc_artifacts = [
                    _make_artifact(
                        "screener",
                        _sc_turn.screener_result,
                        f"Screener: {_sc_turn.screener_result.universe_name} · {period_label(_sc_turn.period or '')}",
                    )
                ]
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": _sc_turn.response,
                    "type": _sc_turn.response_type,
                    "artifacts": _sc_artifacts,
                }
            )
            st.rerun()

    if (
        not _comp_handled
        and not _ov_handled
        and not _sc_handled
        and st.session_state.get("awaiting_period_for") is None
        and not st.session_state.get("run_analysis_params")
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

        if intent == "company_analysis" and not detected_ticker:
            # Pide analisis sin identificar activo: pedir aclaracion determinista.
            if is_analysis_without_asset(user_input):
                response = (
                    "Claro. Indícame el nombre de la empresa o su ticker y, "
                    "si quieres, el periodo que deseas estudiar.\n\n"
                    "Por ejemplo:\n"
                    "- Analiza Tesla durante el último año.\n"
                    "- Compara Apple y Microsoft desde 2022.\n"
                    "- ¿Cómo está Nvidia?\n\n"
                    "Puedo consultar históricos y último cierre disponible, "
                    "calcular métricas de riesgo, generar gráficos y recuperar "
                    "noticias o evidencias documentales cuando estén disponibles. "
                    "Los datos no deben interpretarse como cotización intradía "
                    "ni como asesoramiento financiero."
                )
                response_type = "analysis_suggestion"
                st.session_state.chat_history.append(
                    {
                        "role": "assistant",
                        "content": response,
                        "type": response_type,
                        "artifacts": [],
                    }
                )
                st.rerun()

        if intent == "company_analysis" and detected_ticker:
            if detected_period:
                confirm = (
                    f"Iniciando análisis de **{detected_ticker}** "
                    f"para el periodo **{period_label(detected_period)}**..."
                )
                st.session_state.chat_history.append(
                    {
                        "role": "assistant",
                        "content": confirm,
                        "type": "analysis_pending",
                        "artifacts": [],
                    }
                )
                st.session_state.run_analysis_params = {
                    "ticker": detected_ticker,
                    "period": detected_period,
                    "question": user_input,
                }
                st.rerun()
            else:
                asset_info = resolve_ticker(detected_ticker)
                st.session_state.awaiting_period_for = {
                    "ticker": detected_ticker,
                    "name": asset_info.name,
                    "question": user_input,
                }
                response = (
                    f"He identificado **{asset_info.name} ({detected_ticker})**. "
                    f"¿Qué periodo quieres analizar? "
                    f"Escribe el periodo directamente: **1m**, **6m**, **1y**, **5y**, **10y**, "
                    f"**25y**, **max** (histórico completo), o cualquier número de años o meses."
                )
                response_type = "analysis_suggestion"
                st.session_state.chat_history.append(
                    {
                        "role": "assistant",
                        "content": response,
                        "type": response_type,
                        "artifacts": [],
                    }
                )
                st.rerun()

        elif intent == "current_price":
            ticker_cp = detected_ticker or (
                result_main.asset.ticker if result_main else None
            )
            if ticker_cp:
                response = handle_current_price(ticker_cp)
            else:
                response = (
                    "No he podido identificar el activo. "
                    "Escribe el ticker directamente: **'precio actual de AAPL'** "
                    "o **'cuánto vale TSLA ahora'**."
                )
            response_type = "current_price"
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": response,
                    "type": response_type,
                    "artifacts": [],
                }
            )
            st.rerun()

        elif intent == "news" and detected_ticker:
            response = (
                f"Puedes ver las noticias recientes de **{detected_ticker}** en la pestaña "
                f"**Noticias recientes** del panel de resultados que aparece debajo. "
                f"Si aún no has analizado ese activo, escribe: "
                f"**'Analiza {detected_ticker} en 1y'** para lanzar el análisis completo.  \n\n"
                f"O escribe **'¿Cómo va {detected_ticker}?'** para una vista rápida con noticias."
            )
            response_type = "news"
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": response,
                    "type": response_type,
                    "artifacts": [],
                }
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
                {
                    "role": "assistant",
                    "content": response,
                    "type": response_type,
                    "artifacts": [],
                }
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
                {
                    "role": "assistant",
                    "content": response,
                    "type": response_type,
                    "artifacts": [],
                }
            )
            st.rerun()

        else:
            # Solo pasar el analisis activo si la vista actual es "analysis";
            # evitar contaminar el contexto con resultados de AAPL/etc. cuando
            # el usuario esta viendo un overview de oro u otro activo.
            _ctx_result = (
                result_main
                if st.session_state.get("active_view", "analysis") == "analysis"
                else None
            )
            with st.spinner("Generando respuesta..."):
                response = chat_general(
                    question=user_input,
                    history=st.session_state.chat_history[:-1],
                    active_result=_ctx_result,
                    intent=intent,
                )
            response_type = "educational"
            st.session_state.chat_history.append(
                {
                    "role": "assistant",
                    "content": response,
                    "type": response_type,
                    "artifacts": [],
                }
            )
            st.rerun()

# ---------------------------------------------------------------------------
# Limpiar conversación
# ---------------------------------------------------------------------------

if st.session_state.get("chat_history"):
    if st.button("Limpiar conversación", key="clear_chat"):
        st.session_state.chat_history = []
        st.session_state.show_welcome = True
        st.session_state.awaiting_period_for = None
        st.session_state.comparison_result = None
        st.session_state.comparison_assets = []
        st.session_state.comparison_period = None
        st.session_state.comparison_chart_types = []
        st.session_state.awaiting_comparison_assets = []
        st.session_state.overview_result = None
        st.session_state.overview_ticker = None
        st.session_state.overview_period = None
        st.session_state.screener_result = None
        st.session_state.screener_universe = None
        st.session_state.screener_criterion = None
        st.session_state.screener_period = None
        st.session_state.screener_top_n = 5
        st.session_state.chart_only_result = None
        st.session_state.last_metric = None
        if st.session_state.get("active_view") in (
            "comparison",
            "overview",
            "screener",
            "chart",
        ):
            st.session_state.active_view = "analysis"
        st.rerun()
