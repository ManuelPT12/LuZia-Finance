"""Servicio de overview de mercado: precio reciente + noticias + interpretacion.

Reutiliza get_prices, get_news, el normalizador de noticias y el interprete LLM.
Degrada de forma controlada: sin precios, sin noticias o sin LLM se conserva toda
la salida estructurada disponible y se anaden limitaciones explicitas.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Callable

from luzia_finance.core.resolver import DataStatus, resolve_ticker
from luzia_finance.market_data.fetcher import MarketDataError, get_prices
from luzia_finance.news.context_builder import normalize_news
from luzia_finance.news.fetcher import get_news
from luzia_finance.news.interpreter import interpret_news
from luzia_finance.overview.schema import OverviewResult

logger = logging.getLogger(__name__)

DEFAULT_PERIOD = "1m"

_UNSET = object()

StepCallback = Callable[[str], None]

_PRICE_TYPE = {
    "yfinance": "último cierre disponible",
    "cache": "caché local",
}

_NEWS_DISCLAIMER = (
    "Las noticias se muestran como contexto externo reciente y pueden contener "
    "informacion incompleta. Esta sintesis no constituye asesoramiento financiero."
)


def _utc_now() -> str:
    return datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_overview(
    ticker: str,
    period: str = DEFAULT_PERIOD,
    question: str = "",
    provider: Any = _UNSET,
    on_step: StepCallback | None = None,
) -> OverviewResult:
    """Construye un OverviewResult. No lanza por fallos de red: degrada."""

    def _step(msg: str) -> None:
        logger.info(msg)
        if on_step is not None:
            on_step(msg)

    _step("Resolviendo activo...")
    asset = resolve_ticker(ticker)
    company_name = asset.name

    _step("Consultando ultimo precio disponible y serie reciente...")
    series = None
    try:
        series = get_prices(ticker=ticker, period=period)
    except (MarketDataError, ValueError) as exc:
        logger.warning("Sin datos de mercado para %s: %s", ticker, exc)
        series = None

    last_price: float | None = None
    price_date = ""
    recent_change_pct: float | None = None
    price_type = "datos no disponibles"
    data_source = "yfinance"
    limitations: list[str] = []

    if series is not None and not series.is_empty():
        records = series.records
        last = records[-1]
        last_price = last.close
        price_date = last.date
        data_source = getattr(series, "source", "yfinance")
        price_type = _PRICE_TYPE.get(data_source, "último cierre disponible")
        if asset.status == DataStatus.UNKNOWN:
            price_type = "datos simulados"
        first = records[0]
        if first.close:
            recent_change_pct = (last.close - first.close) / first.close * 100.0
    else:
        limitations.append(
            "No se han recuperado precios recientes; no se muestra cotización."
        )

    _step("Consultando noticias recientes...")
    try:
        articles = get_news(ticker=ticker, max_items=12)
    except Exception as exc:  # noqa: BLE001 - degradar noticias
        logger.warning("Error obteniendo noticias de %s: %s", ticker, exc)
        articles = []

    _step("Eliminando duplicados y preparando contexto...")
    news_items = normalize_news(articles, ticker=ticker, source="yfinance")

    llm_summary = ""
    llm_available = False
    if provider is _UNSET:
        from luzia_finance.llm.report_generator import build_provider_from_config

        provider = build_provider_from_config()

    if not news_items:
        limitations.append(
            "No se han recuperado noticias recientes suficientes para generar "
            "una interpretación fiable."
        )
    else:
        _step("Interpretando noticias...")
        interp = interpret_news(
            ticker=ticker,
            question=question,
            news_items=news_items,
            provider=provider,
        )
        if interp.ok:
            llm_summary = interp.text
            llm_available = True
        else:
            limitations.append(
                "La interpretación automática no está disponible. Se muestran las "
                "noticias recuperadas sin síntesis LLM."
            )
            logger.info("Overview sin sintesis LLM: %s", interp.reason)

    if price_type in ("último cierre disponible", "caché local"):
        limitations.append(
            "El precio mostrado es el último cierre disponible, no una cotización "
            "intradía en tiempo real."
        )
    limitations.append(_NEWS_DISCLAIMER)

    _step("Revisando coherencia...")
    result = OverviewResult(
        ticker=asset.ticker,
        company_name=company_name,
        last_price=last_price,
        price_date=price_date,
        price_type=price_type,
        recent_change_pct=recent_change_pct,
        period=period,
        price_series=series if (series is not None and not series.is_empty()) else None,
        news_items=news_items,
        llm_summary=llm_summary,
        limitations=limitations,
        data_source=data_source,
        generated_at=_utc_now(),
        llm_available=llm_available,
    )
    _step("Resumen completado.")
    return result
