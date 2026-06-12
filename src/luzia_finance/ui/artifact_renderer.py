"""Renderiza artefactos de conversacion inline en el historial del chat.

Un artefacto es el output estructurado asociado a un turno del asistente:
comparacion, analisis, overview, screener o grafico. Se renderiza justo debajo
del mensaje que lo genero.

El ultimo artefacto (is_latest=True) se muestra en modo completo con todos los
widgets interactivos. Los anteriores se muestran como resumen estatico colapsado
(sin widgets) para evitar conflictos de key de Streamlit y reducir ruido visual.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st


def render_artifact(artifact: dict, *, is_latest: bool = True) -> None:
    """Renderiza un artefacto en su posicion cronologica.

    is_latest=True  -> panel completo interactivo con st.divider.
    is_latest=False -> resumen estatico dentro de st.expander colapsado.
    """
    atype = artifact.get("artifact_type", "")
    title = artifact.get("title", "Resultado")
    payload = artifact.get("payload")

    if is_latest:
        st.divider()
        _render_full(atype, payload)
    else:
        with st.expander(title, expanded=False):
            _render_summary_static(atype, payload)


def _render_full(atype: str, payload) -> None:
    """Panel completo del artefacto (con todos sus widgets interactivos)."""
    if payload is None:
        st.info("Sin datos para mostrar.")
        return
    if atype == "comparison":
        from luzia_finance.ui.comparison_panel import render_comparison

        render_comparison(payload)
    elif atype == "analysis":
        from luzia_finance.ui.analysis_panel import render_analysis

        render_analysis(payload)
    elif atype == "overview":
        from luzia_finance.ui.overview_panel import render_overview

        render_overview(payload)
    elif atype == "screener":
        from luzia_finance.ui.screener_panel import render_screener

        render_screener(payload)
    elif atype == "chart":
        _render_chart_full(payload)
    else:
        st.caption(f"Resultado: {atype}")


def _render_chart_full(payload) -> None:
    title = getattr(payload, "title", "Gráfico")
    st.markdown(f"**{title}**")
    fig = getattr(payload, "figure", None)
    if fig is not None:
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.warning("No se pudo generar el gráfico.")
    st.caption("Fuente: yfinance · último cierre disponible.")


def _render_summary_static(atype: str, payload) -> None:
    """Resumen estatico sin widgets interactivos (para artefactos colapsados).

    No incluye botones, selectores ni formularios para evitar conflictos de key
    cuando varios artefactos del mismo tipo coexisten en la pagina.
    """
    if payload is None:
        st.caption("Sin datos.")
        return

    if atype == "comparison":
        tickers = " vs ".join(a.ticker for a in payload.assets)
        period = payload.requested_period or payload.period
        st.caption(f"Comparación: {tickers} · {period}")
        rows = [
            {
                "Activo": a.ticker,
                "Retorno acum.": f"{a.total_return_pct:.2f}%",
                "Volatilidad": f"{a.annualized_volatility_pct:.2f}%",
                "Max Drawdown": f"{a.max_drawdown_pct:.2f}%",
            }
            for a in payload.assets
        ]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    elif atype == "analysis":
        name = payload.asset.name if hasattr(payload, "asset") else "?"
        ticker = payload.asset.ticker if hasattr(payload, "asset") else "?"
        period = getattr(payload, "period", "")
        st.caption(f"{name} ({ticker}) · {period}")
        if hasattr(payload, "metrics"):
            m = payload.metrics
            st.caption(
                f"Volatilidad: {m.volatility_annualized * 100:.2f}% · "
                f"VaR 95%: {m.var_95_hist * 100:.2f}% · "
                f"Max DD: {m.max_drawdown * 100:.2f}%"
            )

    elif atype == "overview":
        price_str = f"{payload.last_price:.2f}" if payload.last_price else "N/D"
        change_str = ""
        if payload.recent_change_pct is not None:
            change_str = f" · Variación: {payload.recent_change_pct:+.2f}%"
        st.caption(
            f"{payload.company_name} ({payload.ticker}) · "
            f"{payload.period} · Precio: {price_str}{change_str}"
        )

    elif atype == "screener":
        st.caption(
            f"{payload.universe_name} · {payload.requested_period} · "
            f"{len(payload.entries)} activos analizados"
        )
        rows = [
            {"#": e.rank, "Ticker": e.ticker, "Empresa": e.name}
            for e in payload.entries[:5]
        ]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    elif atype == "chart":
        fig = getattr(payload, "figure", None)
        if fig is not None:
            st.plotly_chart(fig, use_container_width=True)

    else:
        st.caption(f"Resultado: {atype}")
