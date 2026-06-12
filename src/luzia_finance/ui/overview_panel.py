import streamlit as st

from luzia_finance.catalog.descriptor import (
    asset_limitation,
    describe_asset,
    descriptor_caption,
    futures_note,
)
from luzia_finance.overview.schema import OverviewResult
from luzia_finance.visualization.plotly_charts import price_chart

_NEWS_DISCLAIMER = (
    "Las noticias se muestran como contexto externo reciente y pueden contener "
    "informacion incompleta. Esta sintesis no constituye asesoramiento financiero."
)

_OVERVIEW_PERIODS = ["1m", "3m", "6m"]


def render_overview(result: OverviewResult) -> None:
    # Cabecera
    st.subheader(f"Situación reciente: {result.company_name} ({result.ticker})")

    _desc = describe_asset(result.ticker)
    if _desc.asset_type != "unknown":
        st.caption(descriptor_caption(result.ticker))
        _note = futures_note(result.ticker)
        if _note:
            st.warning(_note)

    cols = st.columns(3)
    if result.last_price is not None:
        delta = None
        if result.recent_change_pct is not None:
            delta = f"{result.recent_change_pct:+.2f}% ({result.period})"
        cols[0].metric("Último precio disponible", f"{result.last_price:.2f}", delta)
    else:
        cols[0].metric("Último precio disponible", "N/D")
    cols[1].metric("Fecha del dato", result.price_date or "N/D")
    cols[2].metric("Fuente", result.data_source)

    st.caption(
        f"Tipo de dato: {result.price_type}. "
        "El precio mostrado es el último cierre disponible, no una cotización "
        "intradía en tiempo real."
    )

    # Grafico
    if result.price_series is not None:
        fig = price_chart(result.price_series)
        if fig is not None:
            st.plotly_chart(fig, use_container_width=True)
        st.caption("Período del gráfico: " + result.period)
        sel_cols = st.columns(len(_OVERVIEW_PERIODS))
        for i, p in enumerate(_OVERVIEW_PERIODS):
            if sel_cols[i].button(p, key=f"ov_period_{p}", use_container_width=True):
                st.session_state["overview_period_request"] = p
                st.rerun()
    else:
        st.info("No se han recuperado precios recientes para mostrar el gráfico.")

    # Sintesis
    if result.llm_available and result.llm_summary:
        st.markdown("#### Síntesis")
        st.markdown(result.llm_summary)
    else:
        st.warning(
            "La interpretación automática no está disponible. Se muestran las "
            "noticias recuperadas sin síntesis LLM."
        )

    # Noticias
    if result.news_items:
        st.markdown("#### Noticias recientes")
        for item in result.news_items:
            meta = " - ".join(p for p in (item.publisher, item.published_at) if p)
            header = f"**[{item.id}]** {item.title}"
            if meta:
                header += f"  \n_{meta}_"
            st.markdown(header)
            if item.url:
                st.markdown(f"[Enlace]({item.url})")
            if item.summary:
                st.caption(item.summary)
    else:
        st.info(
            "No se han recuperado noticias recientes suficientes para generar "
            "una interpretación fiable."
        )

    # Limitaciones
    _instrument_lim = asset_limitation(result.ticker)
    _all_lims = list(result.limitations)
    if _instrument_lim and _instrument_lim not in _all_lims:
        _all_lims.insert(0, _instrument_lim)
    if _all_lims:
        with st.expander("Limitaciones"):
            for lim in _all_lims:
                st.markdown(f"- {lim}")

    st.caption(_NEWS_DISCLAIMER)
