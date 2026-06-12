"""Orquestacion del turno de overview de mercado para la UI.

Codigo puro y testeable (no importa Streamlit). Decide via ConversationAgent y
ejecuta via ToolExecutor, reutilizando build_market_overview, get_recent_news e
interpret_news. Mantiene el contexto incremental del overview activo.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Callable

from luzia_finance.agents.conversation_agent import ConversationState, handle_turn
from luzia_finance.agents.response_composer import (
    compose_news_list,
    compose_overview_response,
)
from luzia_finance.agents.schemas import ProgressEvent
from luzia_finance.agents.tool_executor import execute_plan
from luzia_finance.overview.schema import OverviewResult

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[ProgressEvent], None]

TOOL_PROGRESS_LABELS = {
    "resolve_assets": "Resolviendo activo...",
    "build_market_overview": (
        "Consultando precio y serie reciente, recuperando noticias e interpretando..."
    ),
    "get_recent_news": "Consultando noticias recientes...",
    "interpret_news": "Interpretando noticias...",
    "render_charts": "Generando gráfico interactivo...",
}


@dataclass
class OverviewTurn:
    response: str
    response_type: str
    overview_result: OverviewResult | None
    ticker: str | None = None
    period: str | None = None
    ran_tools: bool = False
    is_error: bool = False
    switched_away: bool = False  # el usuario pidio otra vista (no overview)
    news_only: bool = False
    limitations: list[str] = field(default_factory=list)


def process_overview_turn(
    user_input: str,
    *,
    has_active_result: bool,
    has_active_comparison: bool,
    active_overview_result: OverviewResult | None,
    overview_ticker: str | None,
    overview_period: str | None,
    on_progress: ProgressCallback | None = None,
) -> OverviewTurn | None:
    """Procesa un turno; None si no es un turno de overview."""
    state = ConversationState(
        has_active_result=has_active_result,
        has_active_comparison=has_active_comparison,
        has_active_overview=active_overview_result is not None,
        overview_ticker=overview_ticker,
        overview_period=overview_period,
    )
    decision = handle_turn(user_input, state)
    plan = decision.plan

    if plan.intent != "market_overview":
        return None

    if plan.clarification_needed:
        return OverviewTurn(
            response=plan.clarification_needed,
            response_type="market_overview",
            overview_result=active_overview_result,
            ticker=overview_ticker,
            period=overview_period,
            ran_tools=False,
        )

    # Seguimiento "solo noticias": reutiliza noticias e interpreta, sin reconstruir.
    if decision.overview_news_only and active_overview_result is not None:
        results = execute_plan(plan, on_progress=on_progress)
        news_res = next((r for r in results if r.tool_name == "get_recent_news"), None)
        items = (
            news_res.data.get("news_items", [])
            if news_res and news_res.success and isinstance(news_res.data, dict)
            else active_overview_result.news_items
        )
        interp_res = next((r for r in results if r.tool_name == "interpret_news"), None)
        summary = ""
        if interp_res and interp_res.success and isinstance(interp_res.data, dict):
            summary = interp_res.data.get("summary", "")
        response = compose_news_list(items)
        if summary:
            response = f"{summary}\n\n---\n\n{response}"
        return OverviewTurn(
            response=response,
            response_type="news",
            overview_result=active_overview_result,
            ticker=overview_ticker,
            period=overview_period,
            ran_tools=True,
            news_only=True,
        )

    # Overview completo (nuevo o cambio de periodo).
    results = execute_plan(plan, on_progress=on_progress)
    ov_res = next((r for r in results if r.tool_name == "build_market_overview"), None)
    if ov_res is None or not ov_res.success:
        err = ov_res.error if ov_res else "No se pudo construir el overview."
        return OverviewTurn(
            response=f"No pude obtener la situacion del activo: {err}",
            response_type="error",
            overview_result=active_overview_result,
            ticker=overview_ticker,
            period=overview_period,
            ran_tools=True,
            is_error=True,
        )

    result: OverviewResult = ov_res.data
    return OverviewTurn(
        response=compose_overview_response(result),
        response_type="market_overview",
        overview_result=result,
        ticker=result.ticker,
        period=result.period,
        ran_tools=True,
        limitations=result.limitations,
    )
