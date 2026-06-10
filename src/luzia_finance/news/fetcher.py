import logging
from datetime import datetime, timezone

from luzia_finance.news import cache as _cache
from luzia_finance.news.schema import NewsArticle

logger = logging.getLogger(__name__)

_MAX_FETCH = 20


def _parse_article(raw: dict) -> NewsArticle | None:
    """Parsea un item de noticias. Soporta el formato legacy y el formato nuevo de yfinance."""
    try:
        # Formato nuevo yfinance (>= 0.2.50 aprox.): {"id": ..., "content": {...}}
        if "content" in raw and isinstance(raw["content"], dict):
            return _parse_new_format(raw["content"])
        # Formato legacy: {"title": ..., "publisher": ..., "link": ..., "providerPublishTime": ...}
        return _parse_legacy_format(raw)
    except Exception as exc:
        logger.debug("Error parsing news article: %s", exc)
        return None


def _parse_new_format(content: dict) -> NewsArticle | None:
    title = (content.get("title") or "").strip()
    if not title:
        return None

    provider = content.get("provider") or {}
    publisher = (provider.get("displayName") or "").strip()

    canonical = content.get("canonicalUrl") or {}
    clickthrough = content.get("clickThroughUrl") or {}
    link = (canonical.get("url") or clickthrough.get("url") or "").strip()

    pub_date = (content.get("pubDate") or content.get("displayTime") or "").strip()
    if pub_date:
        try:
            published_at = datetime.fromisoformat(
                pub_date.replace("Z", "+00:00")
            ).strftime("%Y-%m-%d")
        except ValueError:
            published_at = pub_date[:10]
    else:
        published_at = ""

    summary = (content.get("summary") or content.get("description") or "").strip()
    return NewsArticle(
        title=title,
        publisher=publisher,
        link=link,
        published_at=published_at,
        summary=summary[:400] if summary else "",
    )


def _parse_legacy_format(raw: dict) -> NewsArticle | None:
    title = (raw.get("title") or "").strip()
    if not title:
        return None
    publisher = (raw.get("publisher") or "").strip()
    link = (raw.get("link") or raw.get("url") or "").strip()
    ts = raw.get("providerPublishTime") or 0
    if ts:
        published_at = datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime(
            "%Y-%m-%d"
        )
    else:
        published_at = ""
    summary = (raw.get("summary") or raw.get("description") or "").strip()
    return NewsArticle(
        title=title,
        publisher=publisher,
        link=link,
        published_at=published_at,
        summary=summary[:400] if summary else "",
    )


def get_news(
    ticker: str,
    max_items: int = 8,
    force_refresh: bool = False,
) -> list[NewsArticle]:
    """Obtiene noticias via yfinance. Devuelve lista vacia si falla."""
    if not force_refresh:
        cached = _cache.load(ticker)
        if cached is not None:
            return cached[:max_items]

    try:
        import yfinance as yf

        raw_news = yf.Ticker(ticker).news or []
    except Exception as exc:
        logger.warning("Error fetching news for %s: %s", ticker, exc)
        return []

    articles: list[NewsArticle] = []
    for raw in raw_news[:_MAX_FETCH]:
        article = _parse_article(raw)
        if article:
            articles.append(article)
            if len(articles) >= max_items:
                break

    if articles:
        _cache.save(ticker, articles)
    logger.info("News fetched for %s: %d articles", ticker, len(articles))
    return articles
