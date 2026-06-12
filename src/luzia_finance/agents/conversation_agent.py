"""ConversationAgent: capa conversacional sobre el PlannerAgent.

Aplica el contexto de la sesion (informe activo, comparacion activa, aclaracion de
periodo pendiente) antes de delegar en las reglas del planner. No inventa datos: si
una aclaracion pendiente no se resuelve con el nuevo mensaje, la mantiene; si hay una
comparacion activa, permite modificarla de forma incremental sin repetir la solicitud.
"""

from __future__ import annotations

import logging
import unicodedata
from dataclasses import dataclass, field

from luzia_finance.agents.planner_agent import (
    MAX_COMPARISON_ASSETS,
    _build_company_analysis,
    _resolve_chart_types,
    build_plan,
)
from luzia_finance.agents.schemas import Plan, ToolCall
from luzia_finance.llm.intent_router import (
    extract_chart_types,
    extract_criterion,
    extract_period,
    extract_tickers,
    extract_top_n,
    extract_universe,
)

logger = logging.getLogger(__name__)

# Palabras que, en una comparacion activa, piden anadir un activo.
_ADD_KEYWORDS = (
    "anade",
    "añade",
    "agrega",
    "incluye",
    "suma",
    "anadir",
    "añadir",
    "agregar",
)
# Palabras que piden quitar un activo.
_REMOVE_KEYWORDS = ("quita", "elimina", "retira", "saca", "quitar", "eliminar")
# Interrogativos que indican una pregunta sobre la comparacion activa.
_QUESTION_MARKERS = ("cual", "cuál", "quien", "quién", "que activo", "qué activo")
# Comparadores que confirman que es una pregunta de ranking, no de grafico.
_COMPARATORS = (
    "mayor",
    "menor",
    "mas",
    "más",
    "menos",
    "peor",
    "mejor",
    "caido",
    "caído",
    "cayo",
    "cayó",
    "subido",
    "ganancia",
    "rentable",
    "rinde",
    "comportamiento",
)


# Versiones sin tilde para la deteccion de metricas (insensible a acentos).
_QUESTION_MARKERS_N = ("cual", "quien", "que activo")
_COMPARATORS_N = (
    "mayor",
    "menor",
    "mas",
    "menos",
    "peor",
    "mejor",
    "caido",
    "cayo",
    "subido",
    "ganancia",
    "rentable",
    "rinde",
    "comportamiento",
)


@dataclass
class ConversationState:
    """Contexto conversacional persistido entre turnos."""

    has_active_result: bool = False
    awaiting_period_for: str | None = None
    # Comparacion activa
    has_active_comparison: bool = False
    comparison_assets: list[str] = field(default_factory=list)
    comparison_period: str | None = None
    comparison_chart_types: list[str] = field(default_factory=list)
    # Comparacion pendiente de periodo (el usuario indico activos pero no periodo).
    awaiting_comparison_assets: list[str] = field(default_factory=list)
    # Overview de mercado activo
    has_active_overview: bool = False
    overview_ticker: str | None = None
    overview_period: str | None = None
    # Screener activo
    has_active_screener: bool = False
    screener_universe: str | None = None
    screener_criterion: str | None = None
    screener_period: str | None = None
    screener_top_n: int = 5


@dataclass
class ConversationDecision:
    """Resultado de procesar un turno: el plan y el estado actualizado."""

    plan: Plan
    awaiting_period_for: str | None = None
    # Si la respuesta se compone desde la comparacion activa (sin ejecutar tools),
    # este campo indica la metrica solicitada ('volatility'|'drawdown'|'return'|'var').
    answer_from_context_metric: str | None = None
    # Activos de una comparacion pendiente de periodo (vacio si no hay ninguna).
    awaiting_comparison_assets: list[str] = field(default_factory=list)
    # Seguimiento de overview que solo reutiliza noticias (sin reconstruir todo).
    overview_news_only: bool = False


def _strip_accents(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn"
    )


def _detect_metric(message: str) -> str | None:
    """Detecta si el mensaje es una pregunta de ranking sobre una metrica.

    Devuelve una de: 'return', 'volatility', 'low_volatility', 'drawdown', 'var',
    'risk_adjusted'. None si el mensaje no es una pregunta de ranking. La deteccion
    es insensible a tildes ("volatil" coincide con "volatil" y "volatil").
    """
    norm = _strip_accents(message.lower())
    is_question = "?" in message or any(m in norm for m in _QUESTION_MARKERS_N)
    has_comparator = any(c in norm for c in _COMPARATORS_N)
    if not (is_question and has_comparator):
        return None
    # Menor riesgo / mas estable -> volatilidad ascendente.
    if any(
        k in norm
        for k in (
            "menor riesgo",
            "menos riesgo",
            "menor volatil",
            "menos volatil",
            "mas estable",
            "mas seguro",
        )
    ):
        return "low_volatility"
    if "ajustado al riesgo" in norm or "ajustada al riesgo" in norm or "sharpe" in norm:
        return "risk_adjusted"
    if "drawdown" in norm or "caid" in norm or "cay" in norm:
        return "drawdown"
    if "volatil" in norm or "riesgo" in norm:
        return "volatility"
    if "var" in norm:
        return "var"
    if any(
        k in norm
        for k in (
            "retorno",
            "rentabil",
            "rentable",
            "rendimiento",
            "subido",
            "ganado",
            "ganancia",
            "revaloriz",
            "comportamiento",
            "mejor",
        )
    ):
        return "return"
    return None


def _comparison_tools(
    assets: list[str], period: str, charts: list[str]
) -> list[ToolCall]:
    return [
        ToolCall(name="resolve_assets", args={"tickers": assets}),
        ToolCall(
            name="compare_assets",
            args={"tickers": assets, "period": period, "chart_types": charts},
        ),
        ToolCall(name="render_charts", args={"chart_types": charts}, critical=False),
    ]


def _handle_comparison_followup(
    message: str, state: ConversationState
) -> ConversationDecision | None:
    """Gestiona modificaciones incrementales de una comparacion activa.

    Devuelve None si el mensaje no corresponde a un seguimiento de comparacion,
    para que el flujo normal lo procese.
    """
    lower = message.lower()
    assets = list(state.comparison_assets)
    period = state.comparison_period or "1y"
    charts = list(state.comparison_chart_types) or _resolve_chart_types("")

    # Guarda: si el mensaje es una comparacion nueva (verbo de comparacion +
    # al menos dos activos), no es un seguimiento; lo procesa el flujo normal.
    is_fresh_comparison = (
        any(kw in lower for kw in ("compara", "comparar", " vs ", " versus "))
        and len(extract_tickers(message, limit=10)) >= 2
    )
    if is_fresh_comparison:
        return None

    # 1. Pregunta de ranking sobre la comparacion activa.
    metric = _detect_metric(message)
    if metric:
        new_period = extract_period(message)
        # Si la pregunta implica otro periodo ("este ultimo ano"), recalcular la
        # comparacion para ese periodo y responder la metrica sobre el resultado nuevo.
        if new_period and new_period != period:
            return ConversationDecision(
                plan=Plan(
                    intent="company_comparison",
                    assets=assets,
                    period=new_period,
                    chart_types=charts,
                    context_update=True,
                    tools=_comparison_tools(assets, new_period, charts),
                ),
                answer_from_context_metric=metric,
            )
        return ConversationDecision(
            plan=Plan(
                intent="company_comparison",
                assets=assets,
                period=period,
                context_update=True,
            ),
            answer_from_context_metric=metric,
        )

    # 2. Anadir activo: conserva activos y periodo, vuelve a comparar.
    if any(k in lower for k in _ADD_KEYWORDS):
        new_tickers = [t for t in extract_tickers(message, limit=10) if t not in assets]
        if not new_tickers:
            return ConversationDecision(
                plan=Plan(
                    intent="company_comparison",
                    assets=assets,
                    period=period,
                    clarification_needed="Que activo quieres anadir a la comparacion?",
                ),
            )
        combined = assets + new_tickers
        if len(combined) > MAX_COMPARISON_ASSETS:
            return ConversationDecision(
                plan=Plan(
                    intent="company_comparison",
                    assets=assets,
                    period=period,
                    clarification_needed=(
                        "Para mantener una comparacion legible, selecciona un maximo "
                        f"de {MAX_COMPARISON_ASSETS} activos."
                    ),
                ),
            )
        return ConversationDecision(
            plan=Plan(
                intent="company_comparison",
                assets=combined,
                period=period,
                chart_types=charts,
                context_update=True,
                tools=_comparison_tools(combined, period, charts),
            ),
        )

    # 3. Quitar activo.
    if any(k in lower for k in _REMOVE_KEYWORDS):
        remove = extract_tickers(message, limit=10)
        remaining = [t for t in assets if t not in remove]
        if len(remaining) < 2:
            return ConversationDecision(
                plan=Plan(
                    intent="company_comparison",
                    assets=assets,
                    period=period,
                    clarification_needed=(
                        "Una comparacion necesita al menos dos activos. "
                        "Indica con cual quieres quedarte."
                    ),
                ),
            )
        return ConversationDecision(
            plan=Plan(
                intent="company_comparison",
                assets=remaining,
                period=period,
                chart_types=charts,
                context_update=True,
                tools=_comparison_tools(remaining, period, charts),
            ),
        )

    # 4. Cambio de periodo: conserva activos y graficos, re-descarga datos.
    new_period = extract_period(message)
    if new_period and new_period != period:
        return ConversationDecision(
            plan=Plan(
                intent="company_comparison",
                assets=assets,
                period=new_period,
                chart_types=charts,
                context_update=True,
                tools=_comparison_tools(assets, new_period, charts),
            ),
        )

    # 5. Cambio solo de graficos: conserva activos y periodo, solo render_charts.
    requested_charts = extract_chart_types(message)
    if requested_charts:
        return ConversationDecision(
            plan=Plan(
                intent="company_comparison",
                assets=assets,
                period=period,
                chart_types=requested_charts,
                context_update=True,
                tools=[
                    ToolCall(
                        name="render_charts",
                        args={"chart_types": requested_charts},
                        critical=False,
                    )
                ],
            ),
        )

    return None


_NEWS_ONLY_KEYWORDS = (
    "resume solo las noticias",
    "solo las noticias",
    "solo noticias",
    "resume las noticias",
    "resumen de noticias",
    "muestrame las noticias",
    "muéstrame las noticias",
)


def _overview_tools(ticker: str, period: str) -> list[ToolCall]:
    return [
        ToolCall(name="resolve_assets", args={"tickers": [ticker]}),
        ToolCall(
            name="build_market_overview",
            args={"ticker": ticker, "period": period},
        ),
        ToolCall(
            name="render_charts", args={"chart_types": ["price_line"]}, critical=False
        ),
    ]


def _handle_overview_followup(
    message: str, state: ConversationState
) -> ConversationDecision | None:
    """Modificaciones incrementales de un overview activo. None si no aplica."""
    lower = message.lower()
    ticker = state.overview_ticker
    period = state.overview_period or "1m"
    if not ticker:
        return None

    # Si el mensaje introduce otro activo o una comparacion, no es seguimiento.
    if any(kw in lower for kw in ("compara", "comparar", " vs ", " versus ")):
        return None
    other_tickers = [t for t in extract_tickers(message, limit=10) if t != ticker]
    if other_tickers:
        return None

    # 1. Resumen solo de noticias: reutiliza noticias, no reconstruye el overview.
    if any(kw in lower for kw in _NEWS_ONLY_KEYWORDS):
        return ConversationDecision(
            plan=Plan(
                intent="market_overview",
                assets=[ticker],
                period=period,
                context_update=True,
                tools=[
                    ToolCall(name="get_recent_news", args={"ticker": ticker}),
                    ToolCall(
                        name="interpret_news",
                        args={"ticker": ticker, "question": message},
                        critical=False,
                    ),
                ],
            ),
            overview_news_only=True,
        )

    # 2. Cambio de periodo del grafico: reconstruye el overview con el nuevo periodo.
    new_period = extract_period(message)
    if new_period and new_period != period:
        return ConversationDecision(
            plan=Plan(
                intent="market_overview",
                assets=[ticker],
                period=new_period,
                context_update=True,
                chart_types=["price_line"],
                tools=_overview_tools(ticker, new_period),
            ),
        )

    return None


def _screener_tools(
    universe: str, criterion: str, period: str, top_n: int
) -> list[ToolCall]:
    return [
        ToolCall(
            name="screen_assets",
            args={
                "universe": universe,
                "criterion": criterion,
                "period": period,
                "top_n": top_n,
            },
        ),
    ]


def _handle_screener_followup(
    message: str, state: ConversationState
) -> ConversationDecision | None:
    """Modificaciones incrementales de un screener activo. None si no aplica."""
    lower = message.lower()
    universe = state.screener_universe
    if not universe:
        return None
    # Comparar las primeras se gestiona en la capa de UI (necesita los tickers).
    if any(kw in lower for kw in ("compara", "comparar", " vs ", " versus ")):
        return None
    # Si menciona explicitamente otro universo, es una consulta nueva, no seguimiento.
    new_universe = extract_universe(message)
    if new_universe and new_universe != universe:
        return None

    criterion = state.screener_criterion or "historical_return"
    period = state.screener_period or "1y"
    top_n = state.screener_top_n or 5

    new_criterion = extract_criterion(message)
    new_top_n = extract_top_n(message)
    new_period = extract_period(message)

    if not (new_criterion or new_top_n or new_period):
        return None

    eff_criterion = new_criterion or criterion
    eff_period = new_period or period
    eff_top_n = new_top_n or top_n
    return ConversationDecision(
        plan=Plan(
            intent="screener",
            requires_screener=True,
            universe=universe,
            criterion=eff_criterion,
            period=eff_period,
            top_n=eff_top_n,
            context_update=True,
            tools=_screener_tools(universe, eff_criterion, eff_period, eff_top_n),
        ),
    )


def handle_turn(message: str, state: ConversationState) -> ConversationDecision:
    """Procesa un turno del usuario y devuelve el plan y el estado actualizado."""
    # 1. Si esperabamos un periodo para un ticker concreto, intentar resolverlo.
    if state.awaiting_period_for:
        period = extract_period(message)
        ticker = state.awaiting_period_for
        if period:
            plan = _build_company_analysis(f"analiza {ticker} {period}")
            logger.info("Periodo pendiente resuelto para %s: %s", ticker, period)
            return ConversationDecision(plan=plan, awaiting_period_for=None)
        clarification = (
            f"No he reconocido el periodo. Indica un periodo valido para {ticker}: "
            "por ejemplo 1y, 6m, 5y o historico completo."
        )
        plan = Plan(
            intent="company_analysis",
            assets=[ticker],
            clarification_needed=clarification,
        )
        return ConversationDecision(plan=plan, awaiting_period_for=ticker)

    # 2. Si habia una comparacion pendiente de periodo, intentar completarla.
    if state.awaiting_comparison_assets:
        period = extract_period(message)
        assets = list(state.awaiting_comparison_assets)
        if period:
            charts = _resolve_chart_types(message)
            return ConversationDecision(
                plan=Plan(
                    intent="company_comparison",
                    assets=assets,
                    period=period,
                    chart_types=charts,
                    tools=_comparison_tools(assets, period, charts),
                ),
            )
        clarification = (
            "No he reconocido el periodo. Indica 1 mes, 6 meses, 1 ano, 2 anos, "
            "5 anos o todo el historico."
        )
        return ConversationDecision(
            plan=Plan(
                intent="company_comparison",
                assets=assets,
                clarification_needed=clarification,
            ),
            awaiting_comparison_assets=assets,
        )

    # 3. Si hay comparacion activa, intentar interpretarlo como seguimiento.
    if state.has_active_comparison and state.comparison_assets:
        followup = _handle_comparison_followup(message, state)
        if followup is not None:
            return followup

    # 3b. Si hay overview activo, intentar interpretarlo como seguimiento.
    if state.has_active_overview and state.overview_ticker:
        followup = _handle_overview_followup(message, state)
        if followup is not None:
            return followup

    # 3c. Si hay screener activo, intentar interpretarlo como seguimiento.
    if state.has_active_screener and state.screener_universe:
        followup = _handle_screener_followup(message, state)
        if followup is not None:
            return followup

    # 4. Flujo normal: delegar en las reglas del planner.
    plan = build_plan(message, has_active_result=state.has_active_result)

    # 5. Registrar aclaraciones pendientes para el siguiente turno.
    next_awaiting: str | None = None
    next_comparison_assets: list[str] = []
    if (
        plan.intent == "company_analysis"
        and plan.clarification_needed
        and plan.period is None
        and len(plan.assets) == 1
    ):
        next_awaiting = plan.assets[0]
    elif (
        plan.intent == "company_comparison"
        and plan.clarification_needed
        and plan.period is None
        and len(plan.assets) >= 2
    ):
        next_comparison_assets = list(plan.assets)

    return ConversationDecision(
        plan=plan,
        awaiting_period_for=next_awaiting,
        awaiting_comparison_assets=next_comparison_assets,
    )
