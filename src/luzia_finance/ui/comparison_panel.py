import pandas as pd
import streamlit as st

from luzia_finance.catalog.descriptor import (
    COMMODITY_UNIVERSE_NOTE,
    INDEX_FUND_UNIVERSE_NOTE,
    describe_asset,
    is_future,
    is_index_proxy,
)
from luzia_finance.comparison.report import generate_comparison_zip
from luzia_finance.comparison.schema import ComparisonResult
from luzia_finance.llm.intent_router import DEFAULT_COMPARISON_CHARTS
from luzia_finance.visualization.comparison_charts import (
    build_chart,
    returns_scatter_chart,
)

_DISCLAIMER = (
    "Rentabilidades pasadas no garantizan resultados futuros. "
    "Esta comparacion es informativa y no constituye asesoramiento financiero."
)

# Etiquetas legibles para las pestanas de graficos.
_CHART_LABELS = {
    "normalized_price": "Evolución (base 100)",
    "cumulative_return": "Retorno acumulado",
    "drawdown": "Drawdown",
    "drawdown_comparison": "Drawdown",
    "rolling_volatility": "Volatilidad móvil",
    "rolling_volatility_comparison": "Volatilidad móvil",
    "bar_metrics": "Métricas (barras)",
    "returns": "Retorno",
}


def render_comparison(result: ComparisonResult) -> None:
    tickers_str = " vs ".join(a.ticker for a in result.assets)
    st.subheader(f"Comparación: {tickers_str}")

    requested = result.requested_period or result.period
    effective = result.effective_period or result.period
    period_line = f"Periodo solicitado: {requested}"
    if result.period_adjusted and effective != requested:
        period_line += f" · Periodo efectivo: {effective}"
    rango = ""
    if result.common_start_date and result.common_end_date:
        rango = f" · Rango común: {result.common_start_date} a {result.common_end_date}"
    st.caption(
        f"{period_line}{rango} · "
        f"Sesiones comunes: {result.sessions_count} · "
        f"Fuente: {result.data_source} · "
        f"Generado: {result.generated_at}"
    )

    if result.period_adjusted and result.period_warning:
        st.warning(result.period_warning)
    if result.warning:
        st.warning(result.warning)

    # Notas de instrumento: futuros de materias primas y ETFs proxy indexados.
    _symbols = [a.ticker for a in result.assets]
    if any(is_future(s) for s in _symbols):
        st.info(COMMODITY_UNIVERSE_NOTE)
    if any(is_index_proxy(s) for s in _symbols):
        st.info(INDEX_FUND_UNIVERSE_NOTE)
    _typed = [
        f"{describe_asset(s).symbol}: {describe_asset(s).display_name}"
        for s in _symbols
        if describe_asset(s).asset_type != "unknown"
    ]
    if _typed:
        st.caption("Instrumentos: " + " · ".join(_typed))

    # Tabla resumen
    rows = []
    for a in result.assets:
        sign = "+" if a.total_return_pct >= 0 else ""
        rsign = "+" if a.annualized_return_pct >= 0 else ""
        rows.append(
            {
                "Activo": a.ticker,
                "Empresa": a.name,
                "Retorno acumulado": f"{sign}{a.total_return_pct:.2f}%",
                "Retorno anualizado": f"{rsign}{a.annualized_return_pct:.2f}%",
                "Volatilidad anual.": f"{a.annualized_volatility_pct:.2f}%",
                "VaR 95% diario": f"{a.var_95_daily_pct:.2f}%",
                "Max Drawdown": f"{a.max_drawdown_pct:.2f}%",
                "Sesiones": result.sessions_count,
            }
        )
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    # Graficos: solo los solicitados; si no hay, los de por defecto.
    chart_types = result.chart_types or list(DEFAULT_COMPARISON_CHARTS)
    figures: list[tuple[str, object]] = []
    seen_labels: set[str] = set()
    for ct in chart_types:
        fig = build_chart(ct, result)
        label = _CHART_LABELS.get(ct, ct)
        if fig is not None and label not in seen_labels:
            figures.append((label, fig))
            seen_labels.add(label)

    scatter = returns_scatter_chart(result)
    if scatter is not None:
        figures.append(("Correlación", scatter))

    if figures:
        tabs = st.tabs([label for label, _ in figures])
        for tab, (_, fig) in zip(tabs, figures):
            with tab:
                st.plotly_chart(fig, use_container_width=True)

    # Limitaciones
    with st.expander("Limitaciones y notas metodológicas"):
        st.markdown(
            "- Precios normalizados a base 100 en la primera sesión común.\n"
            "- Métricas calculadas solo sobre las sesiones de mercado comunes a todos "
            "los activos.\n"
            "- Volatilidad: desviación estándar muestral de retornos diarios anualizada.\n"
            "- VaR histórico diario 95%: percentil del 5% de los retornos diarios.\n"
            "- Si el histórico solicitado no existe para todos los activos, se usa el "
            "rango común disponible (sin simular datos)."
        )

    st.divider()
    zip_bytes = generate_comparison_zip(result)
    fname = (
        f"comparacion_{'_'.join(a.ticker for a in result.assets)}_{result.period}.zip"
    )
    st.download_button(
        label="Descargar informe ZIP (Markdown + CSV base100)",
        data=zip_bytes,
        file_name=fname,
        mime="application/zip",
        key="dl_comparison_zip",
    )
    st.caption(_DISCLAIMER)
