"""Tests de graficos Plotly y rolling_volatility.

Smoke tests: verifican que las funciones devuelven el tipo correcto
sin llamar a yfinance ni a Streamlit.
"""

import datetime

import plotly.graph_objects as go

from luzia_finance.analytics.risk_metrics import rolling_volatility
from luzia_finance.market_data.schema import PriceRecord, PriceSeries
from luzia_finance.visualization.plotly_charts import (
    drawdown_chart,
    price_chart,
    returns_chart,
    rolling_volatility_chart,
    volume_chart,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_series(n: int = 100, with_volume: bool = True) -> PriceSeries:
    records = []
    base = datetime.date(2024, 1, 1)
    price = 100.0
    for i in range(n):
        price = max(1.0, price + (0.5 - (i % 7) * 0.15))
        date_str = (base + datetime.timedelta(days=i)).isoformat()
        records.append(
            PriceRecord(
                date=date_str,
                open=price - 0.5,
                high=price + 1.0,
                low=price - 1.0,
                close=price,
                volume=1_000_000 if with_volume else 0,
            )
        )
    return PriceSeries(
        ticker="TEST",
        period="1y",
        interval="1d",
        fetched_at="2024-12-01T10:00:00",
        source="yfinance",
        records=records,
    )


def _empty_series() -> PriceSeries:
    return PriceSeries(
        ticker="TEST",
        period="1y",
        interval="1d",
        fetched_at="2024-12-01T10:00:00",
        source="yfinance",
        records=[],
    )


# ---------------------------------------------------------------------------
# rolling_volatility (risk_metrics)
# ---------------------------------------------------------------------------


class TestRollingVolatility:
    def test_returns_empty_for_short_series(self):
        closes = [100.0] * 30
        assert rolling_volatility(closes, window=30) == []

    def test_returns_empty_for_exactly_window_plus_one(self):
        closes = [100.0 + i * 0.1 for i in range(31)]
        assert rolling_volatility(closes, window=30) == []

    def test_returns_list_for_sufficient_data(self):
        closes = [100.0 + i * 0.1 + (i % 5) * 0.3 for i in range(100)]
        result = rolling_volatility(closes, window=30)
        assert isinstance(result, list)
        assert len(result) > 0

    def test_correct_length(self):
        n = 100
        window = 30
        closes = [100.0 + i * 0.1 for i in range(n)]
        result = rolling_volatility(closes, window=window)
        # N closes → N-1 returns → N-1-window result elements
        assert len(result) == n - 1 - window

    def test_all_values_positive(self):
        closes = [100.0 + (i % 10) * 0.5 + i * 0.01 for i in range(100)]
        result = rolling_volatility(closes, window=30)
        assert all(v >= 0 for v in result)

    def test_constant_series_returns_near_zero(self):
        closes = [100.0] * 100
        result = rolling_volatility(closes, window=30)
        assert all(v == 0.0 or abs(v) < 1e-10 for v in result)


# ---------------------------------------------------------------------------
# price_chart
# ---------------------------------------------------------------------------


class TestPriceChart:
    def test_returns_figure_for_valid_series(self):
        fig = price_chart(_make_series(100))
        assert isinstance(fig, go.Figure)

    def test_returns_none_for_empty_series(self):
        assert price_chart(_empty_series()) is None

    def test_has_one_trace(self):
        fig = price_chart(_make_series(50))
        assert len(fig.data) == 1

    def test_no_exception_for_short_series(self):
        fig = price_chart(_make_series(5))
        assert fig is not None


# ---------------------------------------------------------------------------
# returns_chart
# ---------------------------------------------------------------------------


class TestReturnsChart:
    def test_returns_figure_for_valid_series(self):
        fig = returns_chart(_make_series(100))
        assert isinstance(fig, go.Figure)

    def test_returns_none_for_empty_series(self):
        assert returns_chart(_empty_series()) is None

    def test_yaxis_has_percent_suffix(self):
        fig = returns_chart(_make_series(50))
        assert fig.layout.yaxis.ticksuffix == "%"


# ---------------------------------------------------------------------------
# drawdown_chart
# ---------------------------------------------------------------------------


class TestDrawdownChart:
    def test_returns_figure_for_valid_series(self):
        fig = drawdown_chart(_make_series(100))
        assert isinstance(fig, go.Figure)

    def test_returns_none_for_empty_series(self):
        assert drawdown_chart(_empty_series()) is None

    def test_has_filled_area(self):
        fig = drawdown_chart(_make_series(50))
        assert fig.data[0].fill == "tozeroy"


# ---------------------------------------------------------------------------
# rolling_volatility_chart
# ---------------------------------------------------------------------------


class TestRollingVolatilityChart:
    def test_returns_figure_for_sufficient_data(self):
        fig = rolling_volatility_chart(_make_series(100), window=30)
        assert isinstance(fig, go.Figure)

    def test_returns_none_for_empty_series(self):
        assert rolling_volatility_chart(_empty_series(), window=30) is None

    def test_returns_none_for_insufficient_data(self):
        fig = rolling_volatility_chart(_make_series(20), window=30)
        assert fig is None

    def test_yaxis_has_percent_suffix(self):
        fig = rolling_volatility_chart(_make_series(100), window=30)
        assert "%" in (fig.layout.yaxis.ticksuffix or "")


# ---------------------------------------------------------------------------
# volume_chart
# ---------------------------------------------------------------------------


class TestVolumeChart:
    def test_returns_figure_with_volume(self):
        fig = volume_chart(_make_series(50, with_volume=True))
        assert isinstance(fig, go.Figure)

    def test_returns_none_with_zero_volume(self):
        fig = volume_chart(_make_series(50, with_volume=False))
        assert fig is None

    def test_returns_none_for_empty_series(self):
        assert volume_chart(_empty_series()) is None
