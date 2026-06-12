"""Tests del servicio de overview de mercado (Etapa 6)."""

from unittest.mock import MagicMock, patch

from luzia_finance.news.schema import NewsArticle
from luzia_finance.overview.service import build_overview


def _series(closes, source="yfinance"):
    records = []
    for i, c in enumerate(closes):
        r = MagicMock()
        r.close = c
        r.date = f"2024-01-{i + 1:02d}"
        records.append(r)
    s = MagicMock()
    s.records = records
    s.is_empty.return_value = len(records) == 0
    s.source = source
    return s


def _news(n=2):
    return [
        NewsArticle(
            title=f"Titular {i}",
            publisher="Reuters",
            link="http://x",
            published_at=f"2024-01-{i:02d}",
            summary="Resumen",
        )
        for i in range(1, n + 1)
    ]


class _Prov:
    def complete(self, system, user):
        return "Hechos: [NEWS_01] avances. Interpretacion prudente. Limitaciones."


def _patch(series, news):
    return (
        patch("luzia_finance.overview.service.get_prices", return_value=series),
        patch("luzia_finance.overview.service.get_news", return_value=news),
    )


class TestBuildOverview:
    def test_full_overview(self):
        p1, p2 = _patch(_series([100.0, 110.0]), _news())
        with p1, p2:
            r = build_overview("NVDA", provider=_Prov())
        assert r.last_price == 110.0
        assert r.price_date == "2024-01-02"
        assert r.recent_change_pct is not None
        assert abs(r.recent_change_pct - 10.0) < 1e-6
        assert r.llm_available is True
        assert "[NEWS_01]" in r.llm_summary

    def test_price_type_not_intraday(self):
        p1, p2 = _patch(_series([100.0, 105.0]), _news())
        with p1, p2:
            r = build_overview("NVDA", provider=_Prov())
        assert r.price_type == "último cierre disponible"
        assert any("intradía" in lim for lim in r.limitations)

    def test_cache_source(self):
        p1, p2 = _patch(_series([100.0, 105.0], source="cache"), _news())
        with p1, p2:
            r = build_overview("NVDA", provider=_Prov())
        assert r.price_type == "caché local"

    def test_no_prices(self):
        p1, p2 = _patch(_series([]), _news())
        with p1, p2:
            r = build_overview("NVDA", provider=_Prov())
        assert r.last_price is None
        assert r.price_series is None
        assert any("precios" in lim.lower() for lim in r.limitations)

    def test_no_news(self):
        p1, p2 = _patch(_series([100.0, 105.0]), [])
        with p1, p2:
            r = build_overview("NVDA", provider=_Prov())
        assert r.news_items == []
        assert r.llm_available is False
        assert any("noticias" in lim.lower() for lim in r.limitations)

    def test_no_groq_fallback(self):
        p1, p2 = _patch(_series([100.0, 105.0]), _news())
        with p1, p2:
            r = build_overview("NVDA", provider=None)
        assert r.llm_available is False
        assert r.llm_summary == ""
        assert any("interpretación automática" in lim.lower() for lim in r.limitations)

    def test_default_period_is_1m(self):
        p1, p2 = _patch(_series([100.0, 105.0]), _news())
        with p1, p2:
            r = build_overview("NVDA", provider=None)
        assert r.period == "1m"

    def test_steps_emitted(self):
        steps = []
        p1, p2 = _patch(_series([100.0, 105.0]), _news())
        with p1, p2:
            build_overview("NVDA", provider=_Prov(), on_step=steps.append)
        assert any("Resolviendo" in s for s in steps)
        assert any("completado" in s.lower() for s in steps)
