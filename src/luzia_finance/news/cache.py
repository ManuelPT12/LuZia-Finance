import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

from luzia_finance.config import NEWS_CACHE_DIR
from luzia_finance.news.schema import NewsArticle

logger = logging.getLogger(__name__)

_TTL_HOURS = 1


def _cache_path(ticker: str) -> Path:
    return NEWS_CACHE_DIR / f"{ticker.upper()}__news.json"


def load(ticker: str) -> list[NewsArticle] | None:
    path = _cache_path(ticker)
    if not path.exists():
        logger.debug("News cache miss: %s", path.name)
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        fetched_at = datetime.fromisoformat(data["fetched_at"])
        if datetime.now(timezone.utc) - fetched_at > timedelta(hours=_TTL_HOURS):
            logger.debug("News cache expired for %s", ticker)
            return None
        articles = [NewsArticle(**a) for a in data["articles"]]
        logger.info("News cache hit: %s (%d articles)", ticker, len(articles))
        return articles
    except Exception as exc:
        logger.warning("News cache read failed for %s: %s", ticker, exc)
        return None


def save(ticker: str, articles: list[NewsArticle]) -> None:
    NEWS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = _cache_path(ticker)
    payload = {
        "ticker": ticker.upper(),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "articles": [
            {
                "title": a.title,
                "publisher": a.publisher,
                "link": a.link,
                "published_at": a.published_at,
                "summary": a.summary,
            }
            for a in articles
        ],
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info("News cache saved: %s (%d articles)", ticker, len(articles))
