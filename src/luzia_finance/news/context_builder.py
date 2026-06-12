"""Normalizacion de noticias y construccion de contexto para el LLM.

Convierte los NewsArticle crudos de yfinance en NewsItem con ids citables
([NEWS_01], ...), deduplicados, ordenados por fecha y truncados de forma segura.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

from luzia_finance.news.schema import NewsArticle

logger = logging.getLogger(__name__)

MAX_NEWS_ITEMS = 8
_SUMMARY_MAX = 280


@dataclass
class NewsItem:
    id: str
    ticker: str
    title: str
    publisher: str
    published_at: str
    url: str
    summary: str
    source: str
    fetched_at: str = field(default="")


def _utc_now() -> str:
    return datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalize_title(title: str) -> str:
    return re.sub(r"\s+", " ", title.strip().lower())


def _safe_truncate(text: str, limit: int = _SUMMARY_MAX) -> str:
    """Trunca sin cortar a mitad de frase cuando es posible."""
    text = text.strip()
    if len(text) <= limit:
        return text
    window = text[:limit]
    # Buscar el final de frase mas cercano dentro de la ventana.
    cut = max(window.rfind(". "), window.rfind("? "), window.rfind("! "))
    if cut >= limit * 0.5:
        return window[: cut + 1].strip()
    space = window.rfind(" ")
    if space > 0:
        return window[:space].strip() + "..."
    return window.strip() + "..."


def normalize_news(
    articles: list[NewsArticle],
    ticker: str,
    source: str = "yfinance",
    max_items: int = MAX_NEWS_ITEMS,
    fetched_at: str | None = None,
) -> list[NewsItem]:
    """Normaliza articulos crudos en NewsItem citables.

    Excluye sin titulo, deduplica por titulo normalizado, ordena por fecha
    descendente, limita a `max_items` y asigna ids [NEWS_01], [NEWS_02], ...
    No inventa summary si no existe.
    """
    fetched = fetched_at or _utc_now()
    seen_titles: set[str] = set()
    cleaned: list[NewsArticle] = []
    for art in articles:
        title = (art.title or "").strip()
        if not title:
            continue
        key = _normalize_title(title)
        if key in seen_titles:
            continue
        seen_titles.add(key)
        cleaned.append(art)

    # Orden por fecha descendente (las vacias al final).
    cleaned.sort(key=lambda a: a.published_at or "", reverse=True)

    items: list[NewsItem] = []
    for idx, art in enumerate(cleaned[:max_items], start=1):
        summary = _safe_truncate(art.summary) if art.summary else ""
        items.append(
            NewsItem(
                id=f"NEWS_{idx:02d}",
                ticker=ticker,
                title=art.title.strip(),
                publisher=(art.publisher or "").strip(),
                published_at=art.published_at or "",
                url=(art.link or "").strip(),
                summary=summary,
                source=source,
                fetched_at=fetched,
            )
        )
    return items


def build_news_context(news_items: list[NewsItem]) -> str:
    """Construye el bloque de texto con las noticias para el prompt del LLM."""
    if not news_items:
        return "No hay noticias disponibles."
    lines: list[str] = []
    for item in news_items:
        parts = [f"[{item.id}] {item.title}"]
        meta = []
        if item.publisher:
            meta.append(item.publisher)
        if item.published_at:
            meta.append(item.published_at)
        if meta:
            parts.append(f"({' - '.join(meta)})")
        if item.summary:
            parts.append(f": {item.summary}")
        lines.append(" ".join(parts))
    return "\n".join(lines)
