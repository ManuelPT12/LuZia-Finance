import json
import pytest

from luzia_finance.market_data import cache as cache_mod
from luzia_finance.market_data import fetcher as fetcher_mod
from luzia_finance.market_data.fetcher import MarketDataError, get_prices
from luzia_finance.market_data.schema import PriceRecord, PriceSeries

# ---------------------------------------------------------------------------
# Fixture: serie de precios local, sin internet
# ---------------------------------------------------------------------------

SAMPLE_RECORDS = [
    PriceRecord(
        date="2025-01-02",
        open=185.00,
        high=188.50,
        low=184.00,
        close=187.20,
        volume=50_000_000,
    ),
    PriceRecord(
        date="2025-01-03",
        open=187.20,
        high=190.00,
        low=186.50,
        close=189.50,
        volume=48_000_000,
    ),
    PriceRecord(
        date="2025-01-06",
        open=189.50,
        high=192.00,
        low=188.00,
        close=191.00,
        volume=52_000_000,
    ),
    PriceRecord(
        date="2025-01-07",
        open=191.00,
        high=193.50,
        low=189.00,
        close=192.80,
        volume=47_000_000,
    ),
    PriceRecord(
        date="2025-01-08",
        open=192.80,
        high=195.00,
        low=191.50,
        close=194.20,
        volume=55_000_000,
    ),
]

SAMPLE_SERIES = PriceSeries(
    ticker="AAPL",
    period="1y",
    interval="1d",
    fetched_at="2025-01-08T12:00:00+00:00",
    source="yfinance",
    records=SAMPLE_RECORDS,
)


@pytest.fixture
def patched_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(cache_mod, "_PRICES_CACHE_DIR", tmp_path)
    return tmp_path


@pytest.fixture
def mock_yfinance(monkeypatch):
    def _fake_fetch(ticker: str, period: str, interval: str) -> PriceSeries:
        return PriceSeries(
            ticker=ticker,
            period=period,
            interval=interval,
            fetched_at="2025-01-08T12:00:00+00:00",
            source="yfinance",
            records=SAMPLE_RECORDS,
        )

    monkeypatch.setattr(fetcher_mod, "_fetch_from_yfinance", _fake_fetch)


# ---------------------------------------------------------------------------
# Tests: cache
# ---------------------------------------------------------------------------


class TestCache:
    def test_save_and_load_roundtrip(self, patched_cache):
        cache_mod.save(SAMPLE_SERIES)
        loaded = cache_mod.load("AAPL", "1y", "1d")

        assert loaded is not None
        assert loaded.ticker == "AAPL"
        assert loaded.period == "1y"
        assert loaded.source == "cache"
        assert len(loaded) == len(SAMPLE_RECORDS)

    def test_load_miss_returns_none(self, patched_cache):
        result = cache_mod.load("XYZ", "1y", "1d")
        assert result is None

    def test_saved_file_is_valid_json(self, patched_cache):
        cache_mod.save(SAMPLE_SERIES)
        files = list(patched_cache.glob("*.json"))
        assert len(files) == 1
        data = json.loads(files[0].read_text(encoding="utf-8"))
        assert data["ticker"] == "AAPL"
        assert len(data["records"]) == len(SAMPLE_RECORDS)

    def test_cache_filename_includes_ticker_period_interval(self, patched_cache):
        cache_mod.save(SAMPLE_SERIES)
        files = list(patched_cache.glob("*.json"))
        assert files[0].name == "AAPL__1y__1d.json"

    def test_load_preserves_record_values(self, patched_cache):
        cache_mod.save(SAMPLE_SERIES)
        loaded = cache_mod.load("AAPL", "1y", "1d")
        first = loaded.records[0]
        assert first.date == "2025-01-02"
        assert first.close == 187.20
        assert first.volume == 50_000_000

    def test_corrupted_cache_returns_none(self, patched_cache):
        bad_file = patched_cache / "AAPL__1y__1d.json"
        bad_file.write_text("not valid json", encoding="utf-8")
        result = cache_mod.load("AAPL", "1y", "1d")
        assert result is None


# ---------------------------------------------------------------------------
# Tests: fetcher
# ---------------------------------------------------------------------------


class TestGetPrices:
    def test_returns_from_cache_when_available(self, patched_cache, monkeypatch):
        cache_mod.save(SAMPLE_SERIES)

        fetch_calls: list[str] = []

        def spy_fetch(ticker, period, interval):
            fetch_calls.append(ticker)
            return SAMPLE_SERIES

        monkeypatch.setattr(fetcher_mod, "_fetch_from_yfinance", spy_fetch)

        result = get_prices("AAPL", "1y", "1d")

        assert result.source == "cache"
        assert len(fetch_calls) == 0

    def test_calls_yfinance_on_cache_miss(self, patched_cache, mock_yfinance):
        result = get_prices("AAPL", "1y", "1d")
        assert len(result) == len(SAMPLE_RECORDS)
        assert result.source == "yfinance"

    def test_saves_to_cache_after_successful_fetch(self, patched_cache, mock_yfinance):
        get_prices("AAPL", "1y", "1d")
        cached = cache_mod.load("AAPL", "1y", "1d")
        assert cached is not None
        assert len(cached) == len(SAMPLE_RECORDS)

    def test_force_refresh_skips_cache(self, patched_cache, monkeypatch):
        cache_mod.save(SAMPLE_SERIES)

        fetch_calls: list[str] = []

        def spy_fetch(ticker, period, interval):
            fetch_calls.append(ticker)
            return SAMPLE_SERIES

        monkeypatch.setattr(fetcher_mod, "_fetch_from_yfinance", spy_fetch)

        get_prices("AAPL", "1y", "1d", force_refresh=True)

        assert len(fetch_calls) == 1

    def test_raises_market_data_error_on_api_failure(self, patched_cache, monkeypatch):
        def failing_fetch(ticker, period, interval):
            raise MarketDataError("API no disponible")

        monkeypatch.setattr(fetcher_mod, "_fetch_from_yfinance", failing_fetch)

        with pytest.raises(MarketDataError, match="API no disponible"):
            get_prices("AAPL", "1y", "1d")

    def test_second_call_hits_cache_not_api(self, patched_cache, monkeypatch):
        fetch_calls: list[str] = []

        def counting_fetch(ticker, period, interval):
            fetch_calls.append(ticker)
            return SAMPLE_SERIES

        monkeypatch.setattr(fetcher_mod, "_fetch_from_yfinance", counting_fetch)

        get_prices("AAPL", "1y", "1d")
        get_prices("AAPL", "1y", "1d")

        assert len(fetch_calls) == 1


# ---------------------------------------------------------------------------
# Tests: schema
# ---------------------------------------------------------------------------


class TestPriceSeries:
    def test_len(self):
        assert len(SAMPLE_SERIES) == 5

    def test_is_empty_false(self):
        assert not SAMPLE_SERIES.is_empty()

    def test_is_empty_true(self):
        empty = PriceSeries(
            ticker="X", period="1y", interval="1d", fetched_at="", source="yfinance"
        )
        assert empty.is_empty()

    def test_closes(self):
        closes = SAMPLE_SERIES.closes()
        assert closes == [187.20, 189.50, 191.00, 192.80, 194.20]

    def test_dates(self):
        dates = SAMPLE_SERIES.dates()
        assert dates[0] == "2025-01-02"
        assert dates[-1] == "2025-01-08"
