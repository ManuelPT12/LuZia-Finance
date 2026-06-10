"""Tests del modulo de noticias."""

import json
from datetime import datetime, timedelta, timezone


from luzia_finance.news.cache import load, save
from luzia_finance.news.fetcher import _parse_article, get_news
from luzia_finance.news.schema import NewsArticle


# ---------------------------------------------------------------------------
# NewsArticle schema
# ---------------------------------------------------------------------------


class TestNewsArticleSchema:
    def test_basic_creation(self):
        article = NewsArticle(
            title="Apple supera expectativas",
            publisher="Reuters",
            link="https://example.com/article",
            published_at="2026-01-15",
        )
        assert article.title == "Apple supera expectativas"
        assert article.summary == ""

    def test_with_summary(self):
        article = NewsArticle(
            title="Titulo",
            publisher="BBC",
            link="",
            published_at="",
            summary="Resumen breve.",
        )
        assert article.summary == "Resumen breve."


# ---------------------------------------------------------------------------
# Cache
# ---------------------------------------------------------------------------


class TestNewsCache:
    def test_save_and_load_roundtrip(self, tmp_path, monkeypatch):
        import luzia_finance.news.cache as cache_mod

        monkeypatch.setattr(cache_mod, "NEWS_CACHE_DIR", tmp_path)

        articles = [
            NewsArticle(
                "Titulo A", "Reuters", "https://a.com", "2026-01-01", "Resumen A"
            ),
            NewsArticle("Titulo B", "Bloomberg", "https://b.com", "2026-01-02"),
        ]
        save("AAPL", articles)
        loaded = load("AAPL")

        assert loaded is not None
        assert len(loaded) == 2
        assert loaded[0].title == "Titulo A"
        assert loaded[1].publisher == "Bloomberg"

    def test_load_miss_returns_none(self, tmp_path, monkeypatch):
        import luzia_finance.news.cache as cache_mod

        monkeypatch.setattr(cache_mod, "NEWS_CACHE_DIR", tmp_path)
        assert load("MSFT") is None

    def test_expired_cache_returns_none(self, tmp_path, monkeypatch):
        import luzia_finance.news.cache as cache_mod

        monkeypatch.setattr(cache_mod, "NEWS_CACHE_DIR", tmp_path)

        articles = [NewsArticle("Titulo", "Reuters", "", "2026-01-01")]
        save("AAPL", articles)

        # Sobrescribir la fecha de guardado con una expirada
        cache_file = tmp_path / "AAPL__news.json"
        data = json.loads(cache_file.read_text(encoding="utf-8"))
        data["fetched_at"] = (
            datetime.now(timezone.utc) - timedelta(hours=2)
        ).isoformat()
        cache_file.write_text(json.dumps(data), encoding="utf-8")

        assert load("AAPL") is None

    def test_corrupted_cache_returns_none(self, tmp_path, monkeypatch):
        import luzia_finance.news.cache as cache_mod

        monkeypatch.setattr(cache_mod, "NEWS_CACHE_DIR", tmp_path)
        (tmp_path / "TSLA__news.json").write_text("corrupted", encoding="utf-8")
        assert load("TSLA") is None

    def test_save_creates_directory(self, tmp_path, monkeypatch):
        import luzia_finance.news.cache as cache_mod

        nested = tmp_path / "a" / "b" / "news"
        monkeypatch.setattr(cache_mod, "NEWS_CACHE_DIR", nested)
        articles = [NewsArticle("T", "P", "", "2026-01-01")]
        save("AAPL", articles)
        assert (nested / "AAPL__news.json").exists()


# ---------------------------------------------------------------------------
# _parse_article
# ---------------------------------------------------------------------------


class TestParseArticle:
    def test_valid_article(self):
        raw = {
            "title": "Tesla supera ventas record",
            "publisher": "Reuters",
            "link": "https://reuters.com/article",
            "providerPublishTime": 1700000000,
        }
        article = _parse_article(raw)
        assert article is not None
        assert article.title == "Tesla supera ventas record"
        assert article.publisher == "Reuters"
        assert article.link == "https://reuters.com/article"
        assert article.published_at != ""

    def test_missing_title_returns_none(self):
        raw = {"publisher": "Reuters", "link": "https://example.com"}
        assert _parse_article(raw) is None

    def test_empty_title_returns_none(self):
        assert _parse_article({"title": "  ", "publisher": "Reuters"}) is None

    def test_summary_truncated(self):
        raw = {"title": "T", "publisher": "P", "summary": "x" * 500}
        article = _parse_article(raw)
        assert article is not None
        assert len(article.summary) <= 400

    def test_no_timestamp_sets_empty_date(self):
        raw = {"title": "T", "publisher": "P"}
        article = _parse_article(raw)
        assert article is not None
        assert article.published_at == ""


# ---------------------------------------------------------------------------
# get_news (con mock de yfinance)
# ---------------------------------------------------------------------------


class TestGetNews:
    def _make_raw(self, n: int = 3) -> list[dict]:
        return [
            {
                "title": f"Noticia {i}",
                "publisher": "Reuters",
                "link": f"https://example.com/{i}",
                "providerPublishTime": 1700000000 + i,
            }
            for i in range(n)
        ]

    def test_returns_articles_from_yfinance(self, tmp_path, monkeypatch):
        import luzia_finance.news.cache as cache_mod
        import types

        monkeypatch.setattr(cache_mod, "NEWS_CACHE_DIR", tmp_path)

        raw_list = self._make_raw(3)
        fake_yf = types.SimpleNamespace(
            Ticker=lambda ticker: types.SimpleNamespace(news=raw_list)
        )
        monkeypatch.setitem(__import__("sys").modules, "yfinance", fake_yf)

        articles = get_news("AAPL", max_items=5, force_refresh=True)
        assert len(articles) == 3
        assert articles[0].title == "Noticia 0"

    def test_returns_cached_without_yfinance(self, tmp_path, monkeypatch):
        import luzia_finance.news.cache as cache_mod

        monkeypatch.setattr(cache_mod, "NEWS_CACHE_DIR", tmp_path)

        cached = [NewsArticle("Noticia cacheada", "Reuters", "", "2026-01-01")]
        save("MSFT", cached)

        articles = get_news("MSFT", force_refresh=False)
        assert len(articles) == 1
        assert articles[0].title == "Noticia cacheada"

    def test_returns_empty_on_yfinance_error(self, tmp_path, monkeypatch):
        import luzia_finance.news.cache as cache_mod
        import types

        monkeypatch.setattr(cache_mod, "NEWS_CACHE_DIR", tmp_path)

        def _bad_ticker(ticker):
            raise RuntimeError("yfinance no disponible")

        fake_yf = types.SimpleNamespace(Ticker=_bad_ticker)
        monkeypatch.setitem(__import__("sys").modules, "yfinance", fake_yf)

        articles = get_news("GOOGL", force_refresh=True)
        assert articles == []

    def test_max_items_respected(self, tmp_path, monkeypatch):
        import luzia_finance.news.cache as cache_mod
        import types

        monkeypatch.setattr(cache_mod, "NEWS_CACHE_DIR", tmp_path)

        raw_list = self._make_raw(10)
        fake_yf = types.SimpleNamespace(
            Ticker=lambda ticker: types.SimpleNamespace(news=raw_list)
        )
        monkeypatch.setitem(__import__("sys").modules, "yfinance", fake_yf)

        articles = get_news("TSLA", max_items=4, force_refresh=True)
        assert len(articles) <= 4
