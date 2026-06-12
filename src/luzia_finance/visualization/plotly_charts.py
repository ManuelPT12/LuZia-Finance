"""Graficos interactivos Plotly para visualizacion web.

Los PNG de matplotlib se mantienen para informes y descargas ZIP.
Este modulo solo genera figuras para st.plotly_chart().
"""

import logging
import math

import plotly.graph_objects as go

from luzia_finance.analytics.risk_metrics import compute_returns, rolling_volatility
from luzia_finance.market_data.schema import PriceSeries
from luzia_finance.visualization.theme import LUZIA_TEMPLATE as _TEMPLATE

logger = logging.getLogger(__name__)

_BLUE = "#22C55E"
_GREEN = "#22C55E"
_RED = "#EF4444"
_AMBER = "#F59E0B"


def _drawdown_series(closes: list[float]) -> list[float]:
    """Drawdown pico-a-valle para cada sesion. Mismo largo que closes."""
    if not closes:
        return []
    peak = closes[0]
    result: list[float] = []
    for price in closes:
        if price > peak:
            peak = price
        result.append((price - peak) / peak if peak > 0 else 0.0)
    return result


def price_chart(series: PriceSeries) -> go.Figure | None:
    """Linea de precio de cierre con rangeslider y anotaciones de maximo/minimo."""
    if series.is_empty():
        return None
    dates = series.dates()
    closes = series.closes()
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=dates,
            y=closes,
            mode="lines",
            line=dict(color=_BLUE, width=2),
            name="Cierre",
            hovertemplate="%{x}<br>Precio: %{y:.2f}<extra></extra>",
        )
    )
    max_idx = closes.index(max(closes))
    min_idx = closes.index(min(closes))
    for idx, label, ay in [(max_idx, "Max", -35), (min_idx, "Min", 35)]:
        fig.add_annotation(
            x=dates[idx],
            y=closes[idx],
            text=f"{label}: {closes[idx]:.2f}",
            showarrow=True,
            arrowhead=2,
            ay=ay,
            font=dict(size=11),
        )
    fig.update_layout(
        template=_TEMPLATE,
        xaxis=dict(rangeslider=dict(visible=True), title="Fecha"),
        yaxis=dict(title="Precio cierre"),
        margin=dict(l=40, r=20, t=20, b=40),
        height=400,
        hovermode="x unified",
        showlegend=False,
    )
    return fig


def returns_chart(series: PriceSeries) -> go.Figure | None:
    """Barras de retornos diarios con color verde/rojo condicional."""
    if series.is_empty():
        return None
    closes = series.closes()
    returns = compute_returns(closes)
    if not returns:
        return None
    dates = series.dates()[1:]
    if len(dates) > len(returns):
        dates = dates[: len(returns)]
    colors = [_GREEN if r >= 0 else _RED for r in returns]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=dates,
            y=[r * 100 for r in returns],
            marker_color=colors,
            name="Retorno diario",
            hovertemplate="%{x}<br>Retorno: %{y:.3f}%<extra></extra>",
        )
    )
    fig.add_hline(y=0, line_width=1, line_color="#94A3B8")
    fig.update_layout(
        template=_TEMPLATE,
        xaxis=dict(title="Fecha"),
        yaxis=dict(title="Retorno diario (%)", ticksuffix="%"),
        margin=dict(l=40, r=20, t=20, b=40),
        height=340,
        showlegend=False,
    )
    return fig


def drawdown_chart(series: PriceSeries) -> go.Figure | None:
    """Area de drawdown pico-a-valle con anotacion del maximo."""
    if series.is_empty():
        return None
    closes = series.closes()
    dates = series.dates()
    dd = _drawdown_series(closes)
    if not dd:
        return None
    max_dd = min(dd)
    max_dd_idx = dd.index(max_dd)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=dates,
            y=[v * 100 for v in dd],
            fill="tozeroy",
            fillcolor="rgba(239,68,68,0.12)",
            line=dict(color=_RED, width=1.5),
            name="Drawdown",
            hovertemplate="%{x}<br>Drawdown: %{y:.2f}%<extra></extra>",
        )
    )
    if math.isfinite(max_dd) and max_dd < 0:
        fig.add_annotation(
            x=dates[max_dd_idx],
            y=max_dd * 100,
            text=f"Max: {max_dd * 100:.2f}%",
            showarrow=True,
            arrowhead=2,
            ay=-30,
            font=dict(size=11, color=_RED),
        )
    fig.update_layout(
        template=_TEMPLATE,
        xaxis=dict(title="Fecha"),
        yaxis=dict(title="Drawdown (%)", ticksuffix="%"),
        margin=dict(l=40, r=20, t=20, b=40),
        height=340,
        showlegend=False,
    )
    return fig


def rolling_volatility_chart(series: PriceSeries, window: int = 30) -> go.Figure | None:
    """Volatilidad movil anualizada. Devuelve None si no hay suficientes sesiones."""
    if series.is_empty():
        return None
    closes = series.closes()
    dates = series.dates()
    vol_series = rolling_volatility(closes, window=window)
    if not vol_series:
        return None
    vol_dates = dates[window : window + len(vol_series)]
    min_len = min(len(vol_dates), len(vol_series))
    vol_dates = vol_dates[:min_len]
    vol_vals = vol_series[:min_len]
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=vol_dates,
            y=[v * 100 for v in vol_vals],
            mode="lines",
            line=dict(color=_AMBER, width=2),
            name=f"Volatilidad movil ({window}s)",
            hovertemplate="%{x}<br>Volatilidad: %{y:.2f}%<extra></extra>",
        )
    )
    fig.update_layout(
        template=_TEMPLATE,
        xaxis=dict(title="Fecha"),
        yaxis=dict(
            title=f"Volatilidad anualizada — ventana {window} sesiones (%)",
            ticksuffix="%",
        ),
        margin=dict(l=40, r=20, t=20, b=40),
        height=340,
        showlegend=False,
    )
    return fig


def volume_chart(series: PriceSeries) -> go.Figure | None:
    """Barras de volumen. Devuelve None si todos los volumenes son 0 o ausentes."""
    if series.is_empty():
        return None
    volumes = [r.volume for r in series.records]
    if not any(v > 0 for v in volumes):
        return None
    dates = series.dates()
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=dates,
            y=volumes,
            marker_color=_BLUE,
            opacity=0.65,
            name="Volumen",
            hovertemplate="%{x}<br>Volumen: %{y:,.0f}<extra></extra>",
        )
    )
    fig.update_layout(
        template=_TEMPLATE,
        xaxis=dict(title="Fecha"),
        yaxis=dict(title="Volumen"),
        margin=dict(l=40, r=20, t=20, b=40),
        height=300,
        showlegend=False,
    )
    return fig
