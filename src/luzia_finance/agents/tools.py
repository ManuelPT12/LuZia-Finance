"""Adaptadores de herramientas y registro explicito (ToolRegistry).

Cada adaptador recibe el dict de argumentos de una ToolCall y devuelve un
ToolResult. El registro es explicito: solo las herramientas listadas aqui pueden
ejecutarse. No hay ejecucion arbitraria de codigo. Las herramientas de etapas
posteriores se registran como diferidas y degradan de forma controlada.
"""

from __future__ import annotations

import logging
from typing import Any, Callable

from luzia_finance.agents.schemas import VALID_CHART_TYPES, ToolResult
from luzia_finance.comparison.service import ComparisonError, run_comparison
from luzia_finance.core.orchestrator import OrchestratorError, run_analysis
from luzia_finance.core.resolver import resolve_ticker
from luzia_finance.market_data.fetcher import MarketDataError, get_prices
from luzia_finance.news.context_builder import normalize_news
from luzia_finance.news.fetcher import get_news
from luzia_finance.news.interpreter import interpret_news as _interpret_news
from luzia_finance.overview.service import build_overview
from luzia_finance.screener.service import ScreenerError, screen_assets
from luzia_finance.screener.universes import UniverseError

logger = logging.getLogger(__name__)

ToolFunc = Callable[[dict[str, Any]], ToolResult]

_DEFAULT_QUESTION = (
    "Analiza los principales riesgos financieros y de negocio del activo."
)

# Centinela para distinguir "proveedor no pasado" de "proveedor None explicito".
_UNSET_PROVIDER = object()


# ---------------------------------------------------------------------------
# Adaptadores con backend real
# ---------------------------------------------------------------------------


def _resolve_assets(args: dict[str, Any]) -> ToolResult:
    tickers = args.get("tickers") or []
    if not tickers:
        return ToolResult(
            tool_name="resolve_assets",
            success=False,
            error="No se han indicado tickers para resolver.",
        )
    resolved = []
    for ticker in tickers:
        info = resolve_ticker(ticker)
        resolved.append(
            {
                "ticker": info.ticker,
                "name": info.name,
                "sector": info.sector,
                "status": info.status.value,
            }
        )
    return ToolResult(
        tool_name="resolve_assets",
        success=True,
        data={"assets": resolved},
        source="catalogo interno",
    )


def _get_current_price(args: dict[str, Any]) -> ToolResult:
    ticker = args.get("ticker")
    if not ticker:
        return ToolResult(
            tool_name="get_current_price",
            success=False,
            error="Falta el ticker para consultar el precio.",
        )
    try:
        series = get_prices(ticker=ticker, period="1m")
    except (MarketDataError, ValueError) as exc:
        return ToolResult(
            tool_name="get_current_price",
            success=False,
            error=f"No se pudieron obtener datos de mercado: {exc}",
        )
    if not series or series.is_empty():
        return ToolResult(
            tool_name="get_current_price",
            success=False,
            error=f"Sin datos de cotizacion para {ticker}.",
        )
    last = series.records[-1]
    prev = series.records[-2] if len(series.records) >= 2 else None
    change_pct: float | None = None
    if prev and prev.close:
        change_pct = (last.close - prev.close) / prev.close * 100
    return ToolResult(
        tool_name="get_current_price",
        success=True,
        data={
            "ticker": ticker,
            "date": last.date,
            "close": last.close,
            "change_pct": change_pct,
        },
        source=series.source,
    )


def _analyze_asset(args: dict[str, Any]) -> ToolResult:
    ticker = args.get("ticker")
    period = args.get("period")
    if not ticker or not period:
        return ToolResult(
            tool_name="analyze_asset",
            success=False,
            error="Faltan ticker o periodo para el analisis.",
        )
    question = args.get("question") or _DEFAULT_QUESTION
    try:
        result = run_analysis(ticker=ticker, question=question, period=period)
    except OrchestratorError as exc:
        return ToolResult(
            tool_name="analyze_asset",
            success=False,
            error=str(exc),
        )
    return ToolResult(
        tool_name="analyze_asset",
        success=True,
        data=result,
        source="pipeline de analisis",
    )


def _compare_assets(args: dict[str, Any]) -> ToolResult:
    tickers = args.get("tickers") or []
    period = args.get("period")
    if len(tickers) < 2 or not period:
        return ToolResult(
            tool_name="compare_assets",
            success=False,
            error="Se requieren al menos dos tickers y un periodo para comparar.",
        )
    chart_types = args.get("chart_types") or []
    try:
        result = run_comparison(tickers=tickers, period=period, chart_types=chart_types)
    except ComparisonError as exc:
        return ToolResult(
            tool_name="compare_assets",
            success=False,
            error=str(exc),
        )
    return ToolResult(
        tool_name="compare_assets",
        success=True,
        data=result,
        source="modulo de comparacion",
    )


def _get_recent_news(args: dict[str, Any]) -> ToolResult:
    ticker = args.get("ticker")
    if not ticker:
        return ToolResult(
            tool_name="get_recent_news",
            success=False,
            error="Falta el ticker para consultar noticias.",
        )
    max_items = int(args.get("max_items", 8))
    articles = get_news(ticker=ticker, max_items=12)
    items = normalize_news(
        articles, ticker=ticker, source="yfinance", max_items=max_items
    )
    return ToolResult(
        tool_name="get_recent_news",
        success=True,
        data={"news_items": items},
        source="yfinance news",
    )


def _interpret_news_tool(args: dict[str, Any]) -> ToolResult:
    ticker = args.get("ticker")
    news_items = args.get("news_items") or []
    if not ticker:
        return ToolResult(
            tool_name="interpret_news",
            success=False,
            error="Falta el ticker para interpretar noticias.",
        )
    if not news_items:
        return ToolResult(
            tool_name="interpret_news",
            success=False,
            error="No hay noticias para interpretar.",
        )
    from luzia_finance.llm.report_generator import build_provider_from_config

    provider = args.get("provider", _UNSET_PROVIDER)
    if provider is _UNSET_PROVIDER:
        provider = build_provider_from_config()
    result = _interpret_news(
        ticker=ticker,
        question=args.get("question", ""),
        news_items=news_items,
        provider=provider,
    )
    return ToolResult(
        tool_name="interpret_news",
        success=result.ok,
        data={"summary": result.text},
        error=None if result.ok else result.reason,
        source="LLM (Groq)",
    )


def _build_market_overview(args: dict[str, Any]) -> ToolResult:
    ticker = args.get("ticker")
    if not ticker:
        return ToolResult(
            tool_name="build_market_overview",
            success=False,
            error="Falta el ticker para el overview de mercado.",
        )
    period = args.get("period", "1m")
    question = args.get("question", "")
    provider = args.get("provider", _UNSET_PROVIDER)
    kwargs: dict[str, Any] = {}
    if provider is not _UNSET_PROVIDER:
        kwargs["provider"] = provider
    result = build_overview(ticker=ticker, period=period, question=question, **kwargs)
    return ToolResult(
        tool_name="build_market_overview",
        success=True,
        data=result,
        source=result.data_source,
    )


def _render_charts(args: dict[str, Any]) -> ToolResult:
    requested = args.get("chart_types") or []
    valid = [c for c in requested if c in VALID_CHART_TYPES]
    invalid = [c for c in requested if c not in VALID_CHART_TYPES]
    if invalid:
        logger.warning("Tipos de grafico no reconocidos descartados: %s", invalid)
    return ToolResult(
        tool_name="render_charts",
        success=True,
        data={"chart_types": valid},
        source="motor de graficos",
    )


# ---------------------------------------------------------------------------
# Adaptadores diferidos (etapas posteriores)
# ---------------------------------------------------------------------------


def _screen_assets(args: dict[str, Any]) -> ToolResult:
    universe = args.get("universe")
    criterion = args.get("criterion")
    if not universe or not criterion:
        return ToolResult(
            tool_name="screen_assets",
            success=False,
            error="Faltan universo o criterio para el screener.",
        )
    period = args.get("period", "1y")
    top_n = int(args.get("top_n", 5))
    try:
        result = screen_assets(
            universe=universe, period=period, criterion=criterion, top_n=top_n
        )
    except (ScreenerError, UniverseError) as exc:
        return ToolResult(tool_name="screen_assets", success=False, error=str(exc))
    return ToolResult(
        tool_name="screen_assets",
        success=True,
        data=result,
        source="universo educativo estatico",
    )


def _deferred(tool_name: str, etapa: str) -> ToolFunc:
    def _adapter(_args: dict[str, Any]) -> ToolResult:
        return ToolResult(
            tool_name=tool_name,  # type: ignore[arg-type]
            success=False,
            error=f"Herramienta '{tool_name}' pendiente de implementacion ({etapa}).",
        )

    return _adapter


# ---------------------------------------------------------------------------
# Registro explicito
# ---------------------------------------------------------------------------

TOOL_REGISTRY: dict[str, ToolFunc] = {
    "resolve_assets": _resolve_assets,
    "get_current_price": _get_current_price,
    "analyze_asset": _analyze_asset,
    "compare_assets": _compare_assets,
    "get_recent_news": _get_recent_news,
    "interpret_news": _interpret_news_tool,
    "build_market_overview": _build_market_overview,
    "render_charts": _render_charts,
    "screen_assets": _screen_assets,
    "get_sec_evidence": _deferred("get_sec_evidence", "Etapa posterior"),
}


def get_tool(name: str) -> ToolFunc | None:
    """Devuelve el adaptador registrado o None si no existe."""
    return TOOL_REGISTRY.get(name)
