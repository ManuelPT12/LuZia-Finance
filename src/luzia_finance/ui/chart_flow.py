"""Flujo de respuesta de grafico unico (chart_only).

Codigo puro y testeable (no importa Streamlit). Obtiene la serie de precios de un
activo y prepara la figura solicitada, devolviendo solo el grafico y un texto breve,
sin informe, RAG, noticias ni panel completo.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from luzia_finance.market_data.fetcher import MarketDataError, get_prices
from luzia_finance.ui.common import period_label
from luzia_finance.visualization import plotly_charts

logger = logging.getLogger(__name__)

# Mapeo de chart_type conversacional a funcion de figura para un solo activo.
_CHART_FUNCS = {
    "price_line": plotly_charts.price_chart,
    "price_bar": plotly_charts.price_chart,
    "normalized_price": plotly_charts.price_chart,
    "returns": plotly_charts.returns_chart,
    "drawdown": plotly_charts.drawdown_chart,
    "rolling_volatility": plotly_charts.rolling_volatility_chart,
    "volume": plotly_charts.volume_chart,
}

_CHART_TITLES = {
    "price_line": "Evolución del precio",
    "price_bar": "Evolución del precio",
    "normalized_price": "Evolución del precio",
    "returns": "Retornos diarios",
    "drawdown": "Caídas (drawdown)",
    "rolling_volatility": "Volatilidad móvil",
    "volume": "Volumen negociado",
}


@dataclass
class ChartTurn:
    response: str
    title: str
    figure: Any | None
    ticker: str
    period: str
    chart_type: str
    is_error: bool = False


def process_chart_only_turn(
    ticker: str,
    period: str,
    chart_types: list[str] | None,
    *,
    name: str | None = None,
) -> ChartTurn:
    """Prepara un unico grafico para el activo y periodo dados."""
    chart_type = (chart_types or ["price_line"])[0]
    if chart_type not in _CHART_FUNCS:
        chart_type = "price_line"
    display_name = name or ticker
    try:
        series = get_prices(ticker=ticker, period=period)
    except (MarketDataError, ValueError) as exc:
        logger.warning("chart_only: fallo al obtener datos de %s: %s", ticker, exc)
        return ChartTurn(
            response=f"No pude obtener datos de mercado para {ticker}: {exc}",
            title="",
            figure=None,
            ticker=ticker,
            period=period,
            chart_type=chart_type,
            is_error=True,
        )
    if not series or series.is_empty():
        return ChartTurn(
            response=f"Sin datos de mercado disponibles para {ticker}.",
            title="",
            figure=None,
            ticker=ticker,
            period=period,
            chart_type=chart_type,
            is_error=True,
        )

    figure = _CHART_FUNCS[chart_type](series)
    title = f"{_CHART_TITLES.get(chart_type, 'Gráfico')} de {display_name} ({ticker})"
    response = (
        f"**{title} — {period_label(period)}**\n\n"
        f"Se muestra {_CHART_TITLES.get(chart_type, 'el gráfico').lower()} de {ticker} "
        f"durante el periodo solicitado.\n\n"
        "Fuente: yfinance · último cierre disponible. "
        "Contenido informativo, no constituye asesoramiento financiero."
    )
    return ChartTurn(
        response=response,
        title=title,
        figure=figure,
        ticker=ticker,
        period=period,
        chart_type=chart_type,
        is_error=False,
    )
