import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from luzia_finance.catalog.descriptor import (
    COMMODITY_UNIVERSE_NOTE,
    INDEX_FUND_UNIVERSE_NOTE,
)
from luzia_finance.llm.intent_router import CRITERION_LABELS
from luzia_finance.screener.schema import ScreenerResult
from luzia_finance.visualization.theme import LUZIA_TEMPLATE as _TEMPLATE

_UNIVERSE_NOTE = {
    "commodities_demo": COMMODITY_UNIVERSE_NOTE,
    "index_funds_demo": INDEX_FUND_UNIVERSE_NOTE,
}

_COLOR = "#22C55E"

_DISCLAIMER = (
    "Este ranking describe datos históricos de un universo educativo estático. "
    "No constituye una recomendación de inversión. Rentabilidades pasadas no "
    "garantizan resultados futuros."
)

_BALANCED_FORMULA = (
    "balanced_score = 0.35 * retorno_norm + 0.25 * rentabilidad_ajustada_norm "
    "+ 0.20 * (1 - volatilidad_norm) + 0.20 * (1 - drawdown_norm). "
    "Normalizacion min-max dentro del universo. Criterio educativo, no estandarizado."
)

_CRITERION_VALUE = {
    "historical_return": ("total_return_pct", "Retorno acumulado (%)"),
    "lowest_volatility": ("annualized_volatility_pct", "Volatilidad anual. (%)"),
    "lowest_drawdown": ("max_drawdown_pct", "Max drawdown (%)"),
    "highest_risk_adjusted_return": (
        "risk_adjusted_return",
        "Retorno ajustado al riesgo",
    ),
    "balanced_score": ("balanced_score", "Balanced score"),
    "highest_volume": ("average_volume", "Volumen medio"),
}


def _bar_criterion(result: ScreenerResult) -> go.Figure:
    attr, label = _CRITERION_VALUE.get(
        result.criterion, ("total_return_pct", "Retorno acumulado (%)")
    )
    tickers = [e.ticker for e in result.entries]
    values = [getattr(e, attr) or 0 for e in result.entries]
    fig = go.Figure(
        data=[go.Bar(x=tickers, y=values, marker_color=_COLOR, text=values)]
    )
    fig.update_layout(
        title=f"Ranking por {CRITERION_LABELS.get(result.criterion, result.criterion)}",
        yaxis_title=label,
        template=_TEMPLATE,
        margin=dict(l=40, r=20, t=60, b=40),
        showlegend=False,
    )
    return fig


def _scatter_risk_return(result: ScreenerResult) -> go.Figure:
    xs, ys, labels = [], [], []
    for e in result.entries:
        if e.annualized_volatility_pct is not None and e.total_return_pct is not None:
            xs.append(e.annualized_volatility_pct)
            ys.append(e.total_return_pct)
            labels.append(e.ticker)
    fig = go.Figure(
        data=[
            go.Scatter(
                x=xs,
                y=ys,
                mode="markers+text",
                text=labels,
                textposition="top center",
                marker=dict(color=_COLOR, size=10),
            )
        ]
    )
    fig.update_layout(
        title="Retorno frente a volatilidad",
        xaxis_title="Volatilidad anualizada (%)",
        yaxis_title="Retorno acumulado (%)",
        template=_TEMPLATE,
        margin=dict(l=40, r=20, t=60, b=40),
    )
    return fig


def _bar_drawdown(result: ScreenerResult) -> go.Figure:
    tickers = [e.ticker for e in result.entries]
    values = [e.max_drawdown_pct or 0 for e in result.entries]
    fig = go.Figure(
        data=[go.Bar(x=tickers, y=values, marker_color="#EF4444", text=values)]
    )
    fig.update_layout(
        title="Drawdown máximo por activo",
        yaxis_title="Max drawdown (%)",
        template=_TEMPLATE,
        margin=dict(l=40, r=20, t=60, b=40),
        showlegend=False,
    )
    return fig


def render_screener(result: ScreenerResult) -> None:
    st.subheader("Screener educativo - Ranking histórico")
    st.caption(
        f"Universo: {result.universe_name} · Periodo: {result.requested_period} · "
        f"Criterio: {CRITERION_LABELS.get(result.criterion, result.criterion)} · "
        f"Analizados: {len(result.entries) + len(result.excluded)} · "
        f"Excluidos: {len(result.excluded)} · Actualizado: {result.universe_updated_at}"
    )
    st.caption(result.universe_description)
    if result.data_date:
        st.caption(f"Fecha de los datos: {result.data_date}")

    note = _UNIVERSE_NOTE.get(result.universe_id)
    if note:
        st.info(note)

    st.warning(_DISCLAIMER)

    rows = []
    for e in result.entries:
        rows.append(
            {
                "#": e.rank,
                "Ticker": e.ticker,
                "Empresa": e.name,
                "Retorno acum.": _fmt(e.total_return_pct, "%"),
                "Retorno anual.": _fmt(e.annualized_return_pct, "%"),
                "Volatilidad": _fmt(e.annualized_volatility_pct, "%"),
                "VaR 95%": _fmt(e.var_95_pct, "%"),
                "Max DD": _fmt(e.max_drawdown_pct, "%"),
                "Vol. medio": _fmt(e.average_volume, ""),
                "Score": _fmt(e.balanced_score, ""),
            }
        )
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    tabs = st.tabs(["Ranking", "Riesgo-retorno", "Drawdown"])
    with tabs[0]:
        st.plotly_chart(_bar_criterion(result), use_container_width=True)
    with tabs[1]:
        st.plotly_chart(_scatter_risk_return(result), use_container_width=True)
    with tabs[2]:
        st.plotly_chart(_bar_drawdown(result), use_container_width=True)

    with st.expander("Criterio, fórmula y limitaciones"):
        st.markdown(
            f"**Criterio aplicado:** {CRITERION_LABELS.get(result.criterion, result.criterion)}"
        )
        if result.criterion == "balanced_score":
            st.markdown(f"**Formula del balanced score:** {_BALANCED_FORMULA}")
        if result.excluded:
            st.markdown(
                "**Activos excluidos (sin datos suficientes):** "
                + ", ".join(result.excluded)
            )
        for lim in result.limitations:
            st.markdown(f"- {lim}")

    st.caption(_DISCLAIMER)


def _fmt(value: float | None, suffix: str) -> str:
    if value is None:
        return "N/D"
    if suffix == "%":
        return f"{value:.2f}%"
    return f"{value:,.0f}" if abs(value) >= 1000 else f"{value:.3f}"
