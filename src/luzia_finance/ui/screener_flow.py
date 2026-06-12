"""Orquestacion del turno de screener educativo para la UI.

Codigo puro y testeable (no importa Streamlit). Decide via ConversationAgent y
ejecuta via ToolExecutor (screen_assets). Gestiona el contexto incremental, la
oferta de screener ante peticiones de inversion personalizada y el salto a
comparacion de los primeros activos.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Callable

from luzia_finance.agents.conversation_agent import ConversationState, handle_turn
from luzia_finance.agents.schemas import ProgressEvent
from luzia_finance.agents.tool_executor import execute_plan
from luzia_finance.llm.intent_router import (
    extract_period,
    extract_top_n,
    is_investment_request,
)
from luzia_finance.screener.schema import ScreenerResult

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[ProgressEvent], None]

TOOL_PROGRESS_LABELS = {
    "screen_assets": "Cargando universo, consultando históricos y aplicando ranking...",
}

_INVESTMENT_OFFER = (
    "No puedo recomendarte una inversión concreta ni decidir cómo distribuir tu "
    "dinero. Puedo mostrarte una comparación histórica o un screener educativo de "
    "materias primas o ETFs indexados según rentabilidad, volatilidad, drawdown y "
    "riesgo ajustado para ayudarte a investigarlos.\n\n"
    "¿Qué criterio quieres explorar?\n\n"
    "- mayor rentabilidad histórica\n"
    "- menor volatilidad\n"
    "- menor drawdown\n"
    "- equilibrio entre rentabilidad y riesgo\n"
    "- mayor volumen"
)

_BUY_QUESTION = (
    "No puedo recomendar una operación concreta. Puedo comparar los activos mediante "
    "datos históricos, riesgo y noticias recientes para ayudarte a investigarlos."
)

_COMPARE_FIRST_RE = re.compile(
    r"compar\w+.*(primer|primeras|primeros|las dos|los dos|top)", re.IGNORECASE
)


@dataclass
class ScreenerTurn:
    response: str
    response_type: str
    screener_result: ScreenerResult | None
    universe: str | None = None
    criterion: str | None = None
    period: str | None = None
    top_n: int = 5
    ran_tools: bool = False
    is_error: bool = False
    # Salto a comparacion de los primeros activos.
    switch_to_comparison: bool = False
    compare_tickers: list[str] = field(default_factory=list)
    compare_period: str | None = None


def process_screener_turn(
    user_input: str,
    *,
    has_active_result: bool,
    has_active_comparison: bool,
    has_active_overview: bool,
    active_screener_result: ScreenerResult | None,
    universe: str | None,
    criterion: str | None,
    period: str | None,
    top_n: int,
    on_progress: ProgressCallback | None = None,
) -> ScreenerTurn | None:
    """Procesa un turno; None si no es un turno de screener."""
    lower = user_input.lower()

    # 1. "Compara las dos primeras" sobre un screener activo: salta a comparacion.
    if active_screener_result is not None and _COMPARE_FIRST_RE.search(lower):
        n = extract_top_n(user_input) or 2
        tickers = [e.ticker for e in active_screener_result.entries[: max(2, n)]]
        if len(tickers) >= 2:
            return ScreenerTurn(
                response=f"Comparando los primeros activos: {', '.join(tickers)}.",
                response_type="company_comparison",
                screener_result=active_screener_result,
                universe=universe,
                criterion=criterion,
                period=period,
                top_n=top_n,
                switch_to_comparison=True,
                compare_tickers=tickers,
                compare_period=extract_period(user_input) or period or "1y",
            )

    # 2. Peticion de inversion personalizada: rechazo + oferta (independiente del
    #    enrutado, las frases son especificas y no aparecen en consultas de screener).
    if is_investment_request(user_input):
        is_buy_question = any(
            kw in lower for kw in ("comprar", "compras", "compro", "comprarias")
        )
        return ScreenerTurn(
            response=_BUY_QUESTION if is_buy_question else _INVESTMENT_OFFER,
            response_type="rejection",
            screener_result=active_screener_result,
            universe=universe,
            criterion=criterion,
            period=period,
            top_n=top_n,
        )

    state = ConversationState(
        has_active_result=has_active_result,
        has_active_comparison=has_active_comparison,
        has_active_overview=has_active_overview,
        has_active_screener=active_screener_result is not None,
        screener_universe=universe,
        screener_criterion=criterion,
        screener_period=period,
        screener_top_n=top_n,
    )
    decision = handle_turn(user_input, state)
    plan = decision.plan

    if plan.intent != "screener":
        return None

    # 3. Aclaracion (falta universo o criterio).
    if plan.clarification_needed:
        # "Cual comprarias tu?" sobre screener -> respuesta de guardrail especifica.
        return ScreenerTurn(
            response=plan.clarification_needed,
            response_type="screener",
            screener_result=active_screener_result,
            universe=plan.universe or universe,
            criterion=criterion,
            period=period,
            top_n=top_n,
        )

    # 4. Ejecutar el screener.
    results = execute_plan(plan, on_progress=on_progress)
    res = next((r for r in results if r.tool_name == "screen_assets"), None)
    if res is None or not res.success:
        err = res.error if res else "No se pudo ejecutar el screener."
        return ScreenerTurn(
            response=f"No pude completar el screener: {err}",
            response_type="error",
            screener_result=active_screener_result,
            universe=plan.universe,
            criterion=plan.criterion,
            period=plan.period,
            top_n=plan.top_n,
            ran_tools=True,
            is_error=True,
        )

    result: ScreenerResult = res.data
    titulos = ", ".join(f"{e.rank}. {e.ticker}" for e in result.entries)
    response = (
        f"Ranking histórico ({result.universe_name}, criterio: {result.criterion}, "
        f"periodo {result.requested_period}): {titulos}. "
        "Selección informativa, no es una recomendación."
    )
    return ScreenerTurn(
        response=response,
        response_type="screener",
        screener_result=result,
        universe=result.universe_id,
        criterion=result.criterion,
        period=result.requested_period,
        top_n=result.top_n,
        ran_tools=True,
    )
