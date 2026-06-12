"""Tests de la consolidacion de ScreenerResult.data_date."""

from unittest.mock import MagicMock, patch

from luzia_finance.screener.schema import Universe
from luzia_finance.screener.service import _consolidate_data_date, screen_assets


def _entry(last_date):
    e = MagicMock()
    e.last_date = last_date
    return e


class TestConsolidateHelper:
    def test_common_date(self):
        date, lim = _consolidate_data_date([_entry("2024-05-01"), _entry("2024-05-01")])
        assert date == "2024-05-01"
        assert lim is None

    def test_divergent_dates_uses_most_recent(self):
        date, lim = _consolidate_data_date([_entry("2024-05-01"), _entry("2024-05-03")])
        assert date == "2024-05-03"
        assert lim is not None and "no coinciden" in lim.lower()

    def test_no_dates_empty_with_limitation(self):
        date, lim = _consolidate_data_date([_entry(None), _entry(None)])
        assert date == ""
        assert lim is not None


def _series(closes, last_day):
    recs = []
    for i, c in enumerate(closes):
        r = MagicMock()
        r.close = c
        r.volume = 1000
        r.date = f"2024-04-{i + 1:02d}" if i < len(closes) - 1 else last_day
        recs.append(r)
    s = MagicMock()
    s.records = recs
    s.is_empty.return_value = False
    s.source = "yfinance"
    return s


def _info(t):
    from luzia_finance.core.resolver import resolve_ticker

    return resolve_ticker(t)


class TestScreenerSetsDataDate:
    def test_data_date_populated(self):
        data = {
            "GC=F": _series([100 + i for i in range(10)], "2024-04-10"),
            "SI=F": _series([100 + i for i in range(10)], "2024-04-10"),
        }
        uni = Universe(
            id="commodities_demo",
            name="Materias primas",
            description="d",
            tickers=["GC=F", "SI=F"],
            updated_at="2026-06-12",
            limitation="Universo educativo estatico.",
        )
        with (
            patch("luzia_finance.screener.service.load_universe", return_value=uni),
            patch(
                "luzia_finance.screener.service.get_prices",
                side_effect=lambda t, p: data.get(t),
            ),
            patch("luzia_finance.screener.service.resolve_ticker", side_effect=_info),
        ):
            r = screen_assets("commodities_demo", criterion="historical_return")
        assert r.data_date == "2024-04-10"
