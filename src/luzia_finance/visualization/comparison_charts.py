import plotly.graph_objects as go

from luzia_finance.analytics.risk_metrics import compute_returns, rolling_volatility
from luzia_finance.comparison.schema import ComparisonResult
from luzia_finance.visualization.theme import COMPARISON_COLORS as _COLORS
from luzia_finance.visualization.theme import LUZIA_TEMPLATE as _TEMPLATE

_ROLLING_WINDOW = 30


def _rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


def normalized_price_chart(result: ComparisonResult) -> go.Figure:
    fig = go.Figure()
    for i, asset in enumerate(result.assets):
        color = _COLORS[i % len(_COLORS)]
        fig.add_trace(
            go.Scatter(
                x=asset.dates,
                y=asset.closes_base100,
                name=f"{asset.ticker}",
                line=dict(color=color, width=2),
                hovertemplate="%{x}<br>%{y:.2f}<extra>" + asset.ticker + "</extra>",
            )
        )
    fig.add_hline(y=100, line_dash="dash", line_color="#94A3B8", line_width=1)
    fig.update_layout(
        title="Evolucion normalizada (base 100)",
        xaxis_title="Fecha",
        yaxis_title="Valor (base 100)",
        template=_TEMPLATE,
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        xaxis=dict(rangeslider=dict(visible=True)),
        margin=dict(l=40, r=20, t=60, b=40),
    )
    return fig


def returns_bar_chart(result: ComparisonResult) -> go.Figure:
    tickers = [a.ticker for a in result.assets]
    values = [a.total_return_pct for a in result.assets]
    colors = [_COLORS[0] if v >= 0 else "#EF4444" for v in values]
    fig = go.Figure(
        data=[
            go.Bar(
                x=tickers,
                y=values,
                marker_color=colors,
                text=[f"{v:+.1f}%" for v in values],
                textposition="outside",
            )
        ]
    )
    fig.update_layout(
        title="Retorno total en el periodo",
        yaxis_title="Retorno (%)",
        template=_TEMPLATE,
        showlegend=False,
        margin=dict(l=40, r=20, t=60, b=40),
    )
    return fig


def volatility_bar_chart(result: ComparisonResult) -> go.Figure:
    tickers = [a.ticker for a in result.assets]
    values = [a.annualized_volatility_pct for a in result.assets]
    fig = go.Figure(
        data=[
            go.Bar(
                x=tickers,
                y=values,
                marker_color=[
                    _COLORS[i % len(_COLORS)] for i in range(len(result.assets))
                ],
                text=[f"{v:.1f}%" for v in values],
                textposition="outside",
            )
        ]
    )
    fig.update_layout(
        title="Volatilidad anualizada",
        yaxis_title="Volatilidad (%)",
        template=_TEMPLATE,
        showlegend=False,
        margin=dict(l=40, r=20, t=60, b=40),
    )
    return fig


def drawdown_comparison_chart(result: ComparisonResult) -> go.Figure:
    fig = go.Figure()
    for i, asset in enumerate(result.assets):
        color = _COLORS[i % len(_COLORS)]
        closes = asset.closes_base100
        peak = closes[0]
        dds: list[float] = []
        for c in closes:
            if c > peak:
                peak = c
            dds.append((c - peak) / peak * 100.0)
        fig.add_trace(
            go.Scatter(
                x=asset.dates,
                y=dds,
                name=asset.ticker,
                fill="tozeroy",
                fillcolor=_rgba(color, 0.12),
                line=dict(color=color, width=1.5),
                hovertemplate="%{x}<br>%{y:.2f}%<extra>" + asset.ticker + "</extra>",
            )
        )
    fig.update_layout(
        title="Drawdown comparado",
        xaxis_title="Fecha",
        yaxis_title="Drawdown (%)",
        template=_TEMPLATE,
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=40, r=20, t=60, b=40),
    )
    return fig


def cumulative_return_chart(result: ComparisonResult) -> go.Figure:
    """Retorno acumulado en porcentaje (base 100 - 100) por activo."""
    fig = go.Figure()
    for i, asset in enumerate(result.assets):
        color = _COLORS[i % len(_COLORS)]
        cum = [c - 100.0 for c in asset.closes_base100]
        fig.add_trace(
            go.Scatter(
                x=asset.dates,
                y=cum,
                name=asset.ticker,
                line=dict(color=color, width=2),
                hovertemplate="%{x}<br>%{y:+.2f}%<extra>" + asset.ticker + "</extra>",
            )
        )
    fig.add_hline(y=0, line_dash="dash", line_color="#94A3B8", line_width=1)
    fig.update_layout(
        title="Retorno acumulado",
        xaxis_title="Fecha",
        yaxis_title="Retorno acumulado (%)",
        template=_TEMPLATE,
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=40, r=20, t=60, b=40),
    )
    return fig


def rolling_volatility_chart(result: ComparisonResult) -> go.Figure:
    """Volatilidad movil anualizada (ventana de 30 sesiones) por activo."""
    fig = go.Figure()
    for i, asset in enumerate(result.assets):
        color = _COLORS[i % len(_COLORS)]
        rv = rolling_volatility(asset.closes_base100, window=_ROLLING_WINDOW)
        if not rv:
            continue
        x = asset.dates[_ROLLING_WINDOW + 1 : _ROLLING_WINDOW + 1 + len(rv)]
        fig.add_trace(
            go.Scatter(
                x=x,
                y=[v * 100.0 for v in rv],
                name=asset.ticker,
                line=dict(color=color, width=1.8),
                hovertemplate="%{x}<br>%{y:.2f}%<extra>" + asset.ticker + "</extra>",
            )
        )
    fig.update_layout(
        title=f"Volatilidad movil anualizada ({_ROLLING_WINDOW} sesiones)",
        xaxis_title="Fecha",
        yaxis_title="Volatilidad (%)",
        template=_TEMPLATE,
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=40, r=20, t=60, b=40),
    )
    return fig


def bar_metrics_chart(result: ComparisonResult) -> go.Figure:
    """Barras agrupadas: retorno acumulado, volatilidad, VaR 95% y drawdown."""
    tickers = [a.ticker for a in result.assets]
    metrics = [
        ("Retorno total (%)", [a.total_return_pct for a in result.assets]),
        (
            "Volatilidad anual. (%)",
            [a.annualized_volatility_pct for a in result.assets],
        ),
        ("VaR 95% diario (%)", [a.var_95_daily_pct for a in result.assets]),
        ("Max drawdown (%)", [a.max_drawdown_pct for a in result.assets]),
    ]
    fig = go.Figure()
    for j, (label, values) in enumerate(metrics):
        fig.add_trace(
            go.Bar(
                name=label,
                x=tickers,
                y=values,
                marker_color=_COLORS[j % len(_COLORS)],
                text=[f"{v:.1f}" for v in values],
                textposition="outside",
            )
        )
    fig.update_layout(
        title="Metricas comparadas",
        yaxis_title="Valor (%)",
        barmode="group",
        template=_TEMPLATE,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=40, r=20, t=60, b=40),
    )
    return fig


# Despachador por tipo de grafico (tokens del Plan / extract_chart_types).
_CHART_BUILDERS = {
    "normalized_price": normalized_price_chart,
    "cumulative_return": cumulative_return_chart,
    "drawdown": drawdown_comparison_chart,
    "drawdown_comparison": drawdown_comparison_chart,
    "rolling_volatility": rolling_volatility_chart,
    "rolling_volatility_comparison": rolling_volatility_chart,
    "bar_metrics": bar_metrics_chart,
    "returns": returns_bar_chart,
}


def build_chart(chart_type: str, result: ComparisonResult) -> go.Figure | None:
    """Construye una figura para el tipo de grafico dado, o None si no aplica."""
    builder = _CHART_BUILDERS.get(chart_type)
    if builder is None:
        return None
    return builder(result)


def returns_scatter_chart(result: ComparisonResult) -> go.Figure | None:
    """Scatter de retornos diarios. Solo si hay exactamente 2 activos."""
    if len(result.assets) != 2:
        return None
    a0, a1 = result.assets[0], result.assets[1]
    r0 = compute_returns(a0.closes_base100)
    r1 = compute_returns(a1.closes_base100)
    n = min(len(r0), len(r1))
    if n < 5:
        return None
    x = [v * 100 for v in r0[:n]]
    y = [v * 100 for v in r1[:n]]
    fig = go.Figure(
        data=[
            go.Scatter(
                x=x,
                y=y,
                mode="markers",
                marker=dict(color="#22C55E", size=4, opacity=0.55),
                hovertemplate=f"{a0.ticker}: %{{x:.2f}}%<br>{a1.ticker}: %{{y:.2f}}%<extra></extra>",
            )
        ]
    )
    fig.update_layout(
        title=f"Correlacion de retornos: {a0.ticker} vs {a1.ticker}",
        xaxis_title=f"Retorno diario {a0.ticker} (%)",
        yaxis_title=f"Retorno diario {a1.ticker} (%)",
        template=_TEMPLATE,
        margin=dict(l=40, r=20, t=60, b=40),
    )
    return fig
