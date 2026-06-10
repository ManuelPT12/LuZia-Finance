"""Pagina de noticias recientes via yfinance."""

import logging

import streamlit as st

from luzia_finance.news.fetcher import get_news

logger = logging.getLogger(__name__)

st.title("Noticias recientes")
st.caption(
    "Noticias obtenidas via yfinance / Yahoo Finance. "
    "Son contexto externo reciente, no evidencias documentales controladas por el RAG."
)

# ---------------------------------------------------------------------------
# Determinar ticker a usar
# ---------------------------------------------------------------------------

result = st.session_state.get("analysis_result")
default_ticker = result.asset.ticker if result else ""

with st.sidebar:
    st.subheader("Noticias")
    ticker_news = st.text_input(
        "Ticker",
        value=default_ticker,
        placeholder="Ej: AAPL, TSLA",
        help="Escribe el ticker para buscar noticias. Por defecto usa el del analisis activo.",
    )
    max_items = st.slider("Numero de noticias", min_value=3, max_value=10, value=8)
    force_refresh = st.button("Actualizar noticias", use_container_width=True)

# ---------------------------------------------------------------------------
# Obtener y mostrar noticias
# ---------------------------------------------------------------------------

ticker_clean = (ticker_news or "").strip().upper()

if not ticker_clean:
    st.info(
        "Introduce un ticker en el panel lateral, o ejecuta primero un analisis "
        "en la pagina 'Analizar empresa'."
    )
    st.stop()

st.subheader(f"Noticias de {ticker_clean}")

with st.spinner(f"Obteniendo noticias para {ticker_clean}..."):
    try:
        articles = get_news(
            ticker=ticker_clean, max_items=max_items, force_refresh=force_refresh
        )
    except Exception as exc:
        logger.warning("Error fetching news for %s: %s", ticker_clean, exc)
        articles = []

if not articles:
    st.warning(
        f"No se encontraron noticias disponibles para {ticker_clean}. "
        "yfinance puede no devolver noticias para todos los tickers. "
        "Intenta con un ticker diferente o comprueba tu conexion."
    )
    st.stop()

st.caption(f"{len(articles)} noticias encontradas.")
st.divider()

for article in articles:
    with st.container(border=True):
        title_display = article.title if article.title else "(Sin titulo)"
        if article.link:
            st.markdown(f"**[{title_display}]({article.link})**")
        else:
            st.markdown(f"**{title_display}**")

        meta_parts = []
        if article.publisher:
            meta_parts.append(article.publisher)
        if article.published_at:
            meta_parts.append(article.published_at)
        if meta_parts:
            st.caption(" | ".join(meta_parts))

        if article.summary:
            st.markdown(article.summary)

st.divider()
st.info(
    "**Aviso:** Estas noticias son informacion externa reciente y no han sido verificadas "
    "ni procesadas por el sistema RAG. No forman parte de las evidencias documentales "
    "del informe generado. No constituyen base para decisiones de inversion."
)
