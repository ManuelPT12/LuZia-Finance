"""Handlers de respuesta del chat. Devuelven strings para el historial.

Sin Streamlit, sin efectos laterales de UI.
Cada funcion recibe parametros simples y devuelve un string markdown.
"""

import logging

logger = logging.getLogger(__name__)


def handle_current_price(ticker: str) -> str:
    """Precio de cierre mas reciente disponible para el ticker dado."""
    try:
        from luzia_finance.market_data.fetcher import get_prices

        series = get_prices(ticker=ticker, period="1m")
        if series and not series.is_empty():
            last = series.records[-1]
            prev = series.records[-2] if len(series.records) >= 2 else None
            change_str = ""
            if prev and prev.close:
                pct = (last.close - prev.close) / prev.close * 100
                sign = "+" if pct >= 0 else ""
                change_str = f" ({sign}{pct:.2f}% vs sesion anterior)"
            return (
                f"Ultimo precio de cierre disponible para **{ticker}**: "
                f"**{last.close:.2f}**{change_str} ({last.date}).  \n"
                f"Fuente: {series.source} (yfinance / Yahoo Finance).  \n\n"
                f"Este dato corresponde al cierre del último día de mercado disponible, "
                f"no es una cotización en tiempo real. "
                f"No constituye asesoramiento financiero."
            )
    except Exception as exc:
        logger.info("current_price fetch failed for %s: %s", ticker, exc)
    return (
        f"No he podido obtener el precio actual de **{ticker}** en este momento.  \n"
        f"Para analizar el historial y las métricas de riesgo escribe: "
        f"**'Analiza {ticker} en 1y'**."
    )


def handle_market_overview(ticker: str) -> str:
    """Precio reciente mas noticias estructuradas. Sin interpretacion LLM (Fase 2).

    La interpretacion LLM se anadira en Fase 4 (news/interpreter.py).
    """
    from luzia_finance.news.fetcher import get_news

    parts: list[str] = [handle_current_price(ticker)]

    try:
        articles = get_news(ticker=ticker, max_items=6)
    except Exception as exc:
        logger.warning("Error fetching news in market_overview for %s: %s", ticker, exc)
        articles = []

    if not articles:
        parts.append(
            "\n\nNo hay noticias recientes disponibles para este activo en este momento."
        )
    else:
        lines = ["\n\n**Noticias recientes:**"]
        for i, a in enumerate(articles[:6], 1):
            title = a.title or "(Sin titulo)"
            date_pub = f" ({a.published_at})" if a.published_at else ""
            source_str = f" — {a.publisher}" if a.publisher else ""
            if a.link:
                lines.append(f"\n{i}. [{title}]({a.link}){date_pub}{source_str}")
            else:
                lines.append(f"\n{i}. {title}{date_pub}{source_str}")
        parts.append("".join(lines))

    parts.append(
        "\n\n---\n"
        f"*Fuente: yfinance / Yahoo Finance. No constituye asesoramiento financiero.  \n"
        f"Para análisis completo con métricas e informe: **'Analiza {ticker} en 1y'**.*"
    )
    return "".join(parts)


def handle_comparison_pending(tickers: list[str], period: str | None = None) -> str:
    """Respuesta provisional mientras el comparador se implementa (Fase 3)."""
    tickers_str = ", ".join(f"**{t}**" for t in tickers)
    period_hint = f" en **{period}**" if period else ""
    suggestions = "  \n".join(f"- **'Analiza {t} en 1y'**" for t in tickers[:3])
    return (
        f"He identificado los activos para comparar{period_hint}: {tickers_str}.  \n\n"
        f"El comparador interactivo estara disponible en breve.  \n"
        f"Por ahora puedes analizar cada activo individualmente:  \n"
        f"{suggestions}"
    )
