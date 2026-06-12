"""Tests de normalizacion de noticias (Etapa 6)."""

from luzia_finance.news.context_builder import (
    MAX_NEWS_ITEMS,
    build_news_context,
    normalize_news,
)
from luzia_finance.news.schema import NewsArticle


def _art(title, date="2024-01-01", publisher="P", link="http://x", summary=""):
    return NewsArticle(
        title=title,
        publisher=publisher,
        link=link,
        published_at=date,
        summary=summary,
    )


class TestNormalize:
    def test_assigns_sequential_ids(self):
        items = normalize_news([_art("A"), _art("B")], "NVDA")
        assert items[0].id == "NEWS_01"
        assert items[1].id == "NEWS_02"

    def test_excludes_no_title(self):
        items = normalize_news([_art(""), _art("Valida")], "NVDA")
        assert len(items) == 1
        assert items[0].title == "Valida"

    def test_dedup_by_normalized_title(self):
        items = normalize_news([_art("Apple sube"), _art("  apple   SUBE ")], "AAPL")
        assert len(items) == 1

    def test_sorted_descending_by_date(self):
        items = normalize_news(
            [_art("Vieja", "2024-01-01"), _art("Nueva", "2024-03-01")], "X"
        )
        assert items[0].title == "Nueva"
        assert items[1].title == "Vieja"

    def test_limit_max_items(self):
        arts = [
            _art(f"T{i}", f"2024-01-{i + 1:02d}") for i in range(MAX_NEWS_ITEMS + 5)
        ]
        items = normalize_news(arts, "X")
        assert len(items) == MAX_NEWS_ITEMS

    def test_url_preserved(self):
        items = normalize_news([_art("A", link="http://noticia")], "X")
        assert items[0].url == "http://noticia"

    def test_empty_summary_accepted(self):
        items = normalize_news([_art("A", summary="")], "X")
        assert items[0].summary == ""

    def test_safe_truncate_long_summary(self):
        long = "Primera frase corta. " + "x" * 400
        items = normalize_news([_art("A", summary=long)], "X")
        assert len(items[0].summary) <= 300

    def test_ticker_set(self):
        items = normalize_news([_art("A")], "TSLA")
        assert items[0].ticker == "TSLA"


class TestBuildContext:
    def test_includes_ids(self):
        items = normalize_news([_art("Titular uno")], "X")
        ctx = build_news_context(items)
        assert "[NEWS_01]" in ctx
        assert "Titular uno" in ctx

    def test_empty(self):
        assert "No hay noticias" in build_news_context([])
