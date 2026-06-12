"""PlannerAgent: traduce un mensaje del usuario en un Plan ejecutable.

Reglas primero: la intencion, los activos y el periodo se extraen con las reglas
deterministas del intent_router. El planner NUNCA inventa ticker, periodo,
herramientas, universo, criterio ni cifras. Si falta un campo critico, marca
`clarification_needed` en lugar de rellenarlo con un valor por defecto arbitrario.
"""

from __future__ import annotations

import logging

from luzia_finance.agents.schemas import (
    VALID_CHART_TYPES,
    ChartType,
    Plan,
    ResponseScope,
    ToolCall,
)
from luzia_finance.catalog.descriptor import is_commodity, is_index_proxy
from luzia_finance.llm.intent_router import (
    DEFAULT_COMPARISON_CHARTS,
    IntentType,
    extract_chart_types,
    extract_criterion,
    extract_period,
    extract_ticker,
    extract_tickers,
    extract_top_n,
    extract_universe,
    route_intent,
)

MAX_COMPARISON_ASSETS = 4

logger = logging.getLogger(__name__)

# Mapa de la intencion del router a la intencion del plan agentico.
# recommendation y price_prediction colapsan en guardrail.
_INTENT_MAP: dict[IntentType, str] = {
    "educational": "educational",
    "company_analysis": "company_analysis",
    "company_comparison": "company_comparison",
    "news": "news",
    "market_overview": "market_overview",
    "active_report": "active_report",
    "recommendation": "guardrail",
    "price_prediction": "guardrail",
    "current_price": "current_price",
    "screener": "screener",
    "out_of_scope": "out_of_scope",
}

_UNIVERSE_CHOICES = (
    "Tecnologicas seleccionadas, Muestra S&P 500, Muestra Nasdaq, Muestra IBEX, "
    "Materias primas o ETFs proxy indexados"
)
_CRITERION_CHOICES = (
    "mayor rentabilidad historica, menor volatilidad, menor drawdown o "
    "equilibrio entre rentabilidad y riesgo"
)

_ANALYSIS_CHARTS: list[ChartType] = ["price_line", "drawdown", "rolling_volatility"]


def _skip_sec_evidence(ticker: str) -> bool:
    """SEC EDGAR no aplica a materias primas ni a ETFs proxy indexados."""
    return is_commodity(ticker) or is_index_proxy(ticker)


_FULL_REPORT_PHRASES = (
    "informe completo",
    "informe detallado",
    "informe en profundidad",
    "genera un informe",
    "genera el informe",
    "report completo",
)


def _analysis_scope(message: str) -> ResponseScope:
    """full_report si se pide un informe explicito; full_analysis en caso contrario."""
    lower = message.lower()
    if any(p in lower for p in _FULL_REPORT_PHRASES):
        return ResponseScope.full_report
    return ResponseScope.full_analysis


def build_plan(
    message: str,
    has_active_result: bool = False,
) -> Plan:
    """Construye un Plan a partir del mensaje usando reglas deterministas.

    `has_active_result` indica si existe un informe activo en la sesion, lo que
    habilita la intencion `active_report` para preguntas de seguimiento.
    """
    router_intent = route_intent(message, has_active_result=has_active_result)
    plan_intent = _INTENT_MAP[router_intent]
    builder = _BUILDERS.get(plan_intent, _build_educational)
    plan = builder(message)
    logger.info(
        "Plan construido: intent=%s assets=%s period=%s clarification=%s",
        plan.intent,
        plan.assets,
        plan.period,
        bool(plan.clarification_needed),
    )
    return plan


# ---------------------------------------------------------------------------
# Builders por intencion
# ---------------------------------------------------------------------------


def _build_guardrail(_message: str) -> Plan:
    return Plan(intent="guardrail", response_scope=ResponseScope.answer_only)


def _build_out_of_scope(_message: str) -> Plan:
    return Plan(intent="out_of_scope", response_scope=ResponseScope.answer_only)


def _build_educational(_message: str) -> Plan:
    # Las preguntas educativas las responde el LLM general; no requieren herramientas.
    return Plan(intent="educational", response_scope=ResponseScope.answer_only)


def _build_current_price(message: str) -> Plan:
    ticker = extract_ticker(message)
    if not ticker:
        return Plan(
            intent="current_price",
            clarification_needed="De que activo quieres conocer el precio actual?",
        )
    return Plan(
        intent="current_price",
        assets=[ticker],
        response_scope=ResponseScope.answer_only,
        tools=[
            ToolCall(name="resolve_assets", args={"tickers": [ticker]}),
            ToolCall(name="get_current_price", args={"ticker": ticker}),
        ],
    )


def _build_news(message: str) -> Plan:
    ticker = extract_ticker(message)
    if not ticker:
        return Plan(
            intent="news",
            clarification_needed="Sobre que activo quieres ver las noticias recientes?",
        )
    return Plan(
        intent="news",
        assets=[ticker],
        requires_news=True,
        response_scope=ResponseScope.news_only,
        tools=[
            ToolCall(name="resolve_assets", args={"tickers": [ticker]}),
            ToolCall(name="get_recent_news", args={"ticker": ticker}),
        ],
    )


def _build_market_overview(message: str) -> Plan:
    ticker = extract_ticker(message)
    if not ticker:
        return Plan(
            intent="market_overview",
            clarification_needed="De que activo quieres una vista general?",
        )
    period = extract_period(message) or "1m"
    return Plan(
        intent="market_overview",
        assets=[ticker],
        period=period,
        requires_news=True,
        response_scope=ResponseScope.overview_compact,
        chart_types=["price_line"],
        tools=[
            ToolCall(name="resolve_assets", args={"tickers": [ticker]}),
            ToolCall(
                name="build_market_overview",
                args={"ticker": ticker, "period": period, "question": message},
            ),
            ToolCall(
                name="render_charts",
                args={"chart_types": ["price_line"]},
                critical=False,
            ),
        ],
    )


def _build_active_report(_message: str) -> Plan:
    # Pregunta de seguimiento sobre el informe ya generado; usa RAG/contexto.
    return Plan(
        intent="active_report",
        requires_rag=True,
        context_update=True,
        response_scope=ResponseScope.answer_only,
    )


def _build_company_analysis(message: str) -> Plan:
    ticker = extract_ticker(message)
    if not ticker:
        return Plan(
            intent="company_analysis",
            clarification_needed="Que empresa o activo quieres analizar?",
        )
    period = extract_period(message)
    if not period:
        return Plan(
            intent="company_analysis",
            assets=[ticker],
            clarification_needed=(
                f"Que periodo deseas para el analisis de {ticker}? "
                "Por ejemplo: 1y, 6m, 5y o historico completo."
            ),
        )
    tools = [
        ToolCall(name="resolve_assets", args={"tickers": [ticker]}),
        ToolCall(
            name="analyze_asset",
            args={"ticker": ticker, "period": period},
        ),
    ]
    # SEC EDGAR no aplica a materias primas ni a ETFs proxy indexados: solo se
    # solicita evidencia documental para acciones/instrumentos con filings.
    if not _skip_sec_evidence(ticker):
        tools.append(
            ToolCall(name="get_sec_evidence", args={"ticker": ticker}, critical=False)
        )
    tools.append(
        ToolCall(
            name="render_charts",
            args={"chart_types": list(_ANALYSIS_CHARTS)},
            critical=False,
        )
    )
    return Plan(
        intent="company_analysis",
        assets=[ticker],
        period=period,
        requires_rag=True,
        chart_types=list(_ANALYSIS_CHARTS),
        response_scope=_analysis_scope(message),
        tools=tools,
    )


def _resolve_chart_types(message: str) -> list[ChartType]:
    """Tipos de grafico pedidos en lenguaje natural, o los de por defecto."""
    requested = extract_chart_types(message)
    charts = requested or DEFAULT_COMPARISON_CHARTS
    return [c for c in charts if c in VALID_CHART_TYPES]  # type: ignore[misc]


def _build_company_comparison(message: str) -> Plan:
    # Contar todos los tickers para detectar exceso (>4).
    all_tickers = extract_tickers(message, limit=10)
    if len(all_tickers) > MAX_COMPARISON_ASSETS:
        return Plan(
            intent="company_comparison",
            assets=all_tickers[:MAX_COMPARISON_ASSETS],
            clarification_needed=(
                "Para mantener una comparacion legible, selecciona un maximo de "
                f"{MAX_COMPARISON_ASSETS} activos."
            ),
        )
    tickers = all_tickers[:MAX_COMPARISON_ASSETS]
    if len(tickers) < 2:
        return Plan(
            intent="company_comparison",
            assets=tickers,
            clarification_needed=(
                "Indica al menos dos activos para comparar. "
                "Por ejemplo: compara AAPL y MSFT en 1y."
            ),
        )
    period = extract_period(message)
    if not period:
        return Plan(
            intent="company_comparison",
            assets=tickers,
            clarification_needed=(
                "Que periodo quieres comparar? Puedes indicar 1 mes, 6 meses, "
                "1 ano, 2 anos, 5 anos o todo el historico."
            ),
        )
    charts = _resolve_chart_types(message)
    return Plan(
        intent="company_comparison",
        assets=tickers,
        period=period,
        chart_types=charts,
        response_scope=ResponseScope.comparison_summary,
        tools=[
            ToolCall(name="resolve_assets", args={"tickers": tickers}),
            ToolCall(
                name="compare_assets",
                args={"tickers": tickers, "period": period, "chart_types": charts},
            ),
            ToolCall(
                name="render_charts",
                args={"chart_types": charts},
                critical=False,
            ),
        ],
    )


def _build_screener(message: str) -> Plan:
    universe = extract_universe(message)
    if not universe:
        return Plan(
            intent="screener",
            requires_screener=True,
            clarification_needed=(
                "Que universo educativo quieres explorar? "
                f"Opciones: {_UNIVERSE_CHOICES}."
            ),
        )
    criterion = extract_criterion(message)
    if not criterion:
        return Plan(
            intent="screener",
            requires_screener=True,
            universe=universe,
            clarification_needed=(
                f"Que criterio quieres aplicar? Opciones: {_CRITERION_CHOICES}."
            ),
        )
    period = extract_period(message) or "1y"
    top_n = extract_top_n(message) or 5
    return Plan(
        intent="screener",
        requires_screener=True,
        universe=universe,
        criterion=criterion,
        period=period,
        top_n=top_n,
        response_scope=ResponseScope.metrics_only,
        tools=[
            ToolCall(
                name="screen_assets",
                args={
                    "universe": universe,
                    "criterion": criterion,
                    "period": period,
                    "top_n": top_n,
                },
            ),
        ],
    )


_BUILDERS = {
    "guardrail": _build_guardrail,
    "out_of_scope": _build_out_of_scope,
    "educational": _build_educational,
    "current_price": _build_current_price,
    "news": _build_news,
    "market_overview": _build_market_overview,
    "active_report": _build_active_report,
    "company_analysis": _build_company_analysis,
    "company_comparison": _build_company_comparison,
    "screener": _build_screener,
}
