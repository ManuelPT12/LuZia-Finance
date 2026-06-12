"""Tests del servicio del screener (Etapa 7)."""

from unittest.mock import MagicMock, patch

import pytest

from luzia_finance.screener.schema import Universe
from luzia_finance.screener.service import ScreenerError, screen_assets


def _series(closes, volume=1_000_000, source="yfinance"):
    recs = []
    for i, c in enumerate(closes):
        r = MagicMock()
        r.close = c
        r.volume = volume
        r.date = f"2024-01-{i + 1:02d}"
        recs.append(r)
    s = MagicMock()
    s.records = recs
    s.is_empty.return_value = len(recs) == 0
    s.source = source
    return s


def _info(ticker):
    m = MagicMock()
    m.ticker = ticker
    m.name = f"{ticker} Inc."
    m.sector = "Technology"
    return m


def _uni(tickers):
    return Universe(
        id="test_uni",
        name="Test",
        description="d",
        tickers=tickers,
        updated_at="2026-01-01",
        limitation="Universo educativo estatico de prueba.",
    )


# Series con comportamientos distintos para ranking.
_DATA = {
    "AAA": _series([100.0 + i * 2 for i in range(30)], volume=5_000_000),  # sube fuerte
    "BBB": _series([100.0 + i * 0.2 for i in range(30)], volume=1_000_000),  # plano
    "CCC": _series([100.0 - i * 1.0 for i in range(30)], volume=2_000_000),  # baja
}


def _patch(universe_tickers, data=None):
    data = data or _DATA
    return (
        patch(
            "luzia_finance.screener.service.load_universe",
            return_value=_uni(universe_tickers),
        ),
        patch(
            "luzia_finance.screener.service.get_prices",
            side_effect=lambda t, p: data.get(t),
        ),
        patch(
            "luzia_finance.screener.service.resolve_ticker",
            side_effect=_info,
        ),
    )


class TestRanking:
    def test_historical_return_top(self):
        p1, p2, p3 = _patch(["AAA", "BBB", "CCC"])
        with p1, p2, p3:
            r = screen_assets("test_uni", criterion="historical_return", top_n=3)
        assert r.entries[0].ticker == "AAA"
        assert r.entries[0].rank == 1

    def test_lowest_volatility(self):
        p1, p2, p3 = _patch(["AAA", "BBB", "CCC"])
        with p1, p2, p3:
            r = screen_assets("test_uni", criterion="lowest_volatility", top_n=3)
        # BBB es el mas plano -> menor volatilidad
        assert r.entries[0].ticker == "BBB"

    def test_lowest_drawdown(self):
        p1, p2, p3 = _patch(["AAA", "BBB", "CCC"])
        with p1, p2, p3:
            r = screen_assets("test_uni", criterion="lowest_drawdown", top_n=3)
        # AAA monotono creciente -> drawdown 0 (el mayor, menos negativo)
        assert r.entries[0].ticker == "AAA"

    def test_highest_volume(self):
        p1, p2, p3 = _patch(["AAA", "BBB", "CCC"])
        with p1, p2, p3:
            r = screen_assets("test_uni", criterion="highest_volume", top_n=3)
        assert r.entries[0].ticker == "AAA"  # 5M

    def test_risk_adjusted(self):
        p1, p2, p3 = _patch(["AAA", "BBB", "CCC"])
        with p1, p2, p3:
            r = screen_assets(
                "test_uni", criterion="highest_risk_adjusted_return", top_n=3
            )
        assert r.entries[0].risk_adjusted_return is not None

    def test_balanced_score_assigned(self):
        p1, p2, p3 = _patch(["AAA", "BBB", "CCC"])
        with p1, p2, p3:
            r = screen_assets("test_uni", criterion="balanced_score", top_n=3)
        assert all(e.balanced_score is not None for e in r.entries)


class TestEdgeCases:
    def test_excludes_no_data(self):
        empty = _series([])
        data = dict(_DATA)
        data["DDD"] = empty
        p1, p2, p3 = _patch(["AAA", "BBB", "DDD"], data)
        with p1, p2, p3:
            r = screen_assets("test_uni", criterion="historical_return", top_n=5)
        assert "DDD" in r.excluded
        assert all(e.ticker != "DDD" for e in r.entries)

    def test_top_n_clamped(self):
        p1, p2, p3 = _patch(["AAA", "BBB", "CCC"])
        with p1, p2, p3:
            r = screen_assets("test_uni", criterion="historical_return", top_n=50)
        assert r.top_n == 10
        assert len(r.entries) <= 10

    def test_no_valid_assets_raises(self):
        empty = _series([])
        data = {"AAA": empty, "BBB": empty}
        p1, p2, p3 = _patch(["AAA", "BBB"], data)
        with p1, p2, p3:
            with pytest.raises(ScreenerError):
                screen_assets("test_uni", criterion="historical_return")

    def test_invalid_criterion_raises(self):
        p1, p2, p3 = _patch(["AAA", "BBB"])
        with p1, p2, p3:
            with pytest.raises(ScreenerError):
                screen_assets("test_uni", criterion="best_stocks")

    def test_equal_values_balanced_score(self):
        data = {"AAA": _series([100.0] * 30), "BBB": _series([100.0] * 30)}
        p1, p2, p3 = _patch(["AAA", "BBB"], data)
        with p1, p2, p3:
            r = screen_assets("test_uni", criterion="balanced_score", top_n=2)
        # Sin division por cero; scores neutros 0.5
        for e in r.entries:
            assert e.balanced_score == 0.5

    def test_disclaimer_present(self):
        p1, p2, p3 = _patch(["AAA", "BBB", "CCC"])
        with p1, p2, p3:
            r = screen_assets("test_uni", criterion="historical_return", top_n=3)
        joined = " ".join(r.limitations).lower()
        assert "no constituye una recomendacion" in joined


class TestNoRecommendationLanguage:
    def test_no_forbidden_titles(self):
        p1, p2, p3 = _patch(["AAA", "BBB", "CCC"])
        with p1, p2, p3:
            r = screen_assets("test_uni", criterion="historical_return", top_n=3)
        joined = (r.universe_name + " " + " ".join(r.limitations)).lower()
        for forbidden in ("mejores inversiones", "comprar", "cartera sugerida"):
            assert forbidden not in joined
