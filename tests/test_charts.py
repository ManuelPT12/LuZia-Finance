from luzia_finance.analytics.charts import (
    generate_charts,
    plot_drawdown,
    plot_price_series,
    plot_daily_returns,
)
from luzia_finance.market_data.schema import PriceRecord, PriceSeries


# ---------------------------------------------------------------------------
# Dataset minimo con valores conocidos
# ---------------------------------------------------------------------------


def _make_series(n: int = 30) -> PriceSeries:
    records = [
        PriceRecord(
            date=f"2024-01-{i + 1:02d}",
            open=float(100 + i),
            high=float(105 + i),
            low=float(99 + i),
            close=float(100 + i),
            volume=1000,
        )
        for i in range(n)
    ]
    return PriceSeries(
        ticker="TEST",
        period="1m",
        interval="1d",
        fetched_at="2024-01-31T00:00:00+00:00",
        source="test",
        records=records,
    )


# ---------------------------------------------------------------------------
# generate_charts — smoke tests
# ---------------------------------------------------------------------------


class TestGenerateCharts:
    def test_price_png_created(self, tmp_path):
        paths = generate_charts(_make_series(), tmp_path)
        assert (tmp_path / "price_series.png").exists()
        assert "price" in paths

    def test_returns_png_created(self, tmp_path):
        paths = generate_charts(_make_series(), tmp_path)
        assert (tmp_path / "daily_returns.png").exists()
        assert "returns" in paths

    def test_drawdown_png_created(self, tmp_path):
        paths = generate_charts(_make_series(), tmp_path)
        assert (tmp_path / "drawdown.png").exists()
        assert "drawdown" in paths

    def test_returned_paths_are_valid_pngs(self, tmp_path):
        paths = generate_charts(_make_series(), tmp_path)
        for name, path in paths.items():
            assert path.exists(), f"Chart '{name}' no encontrado: {path}"
            assert path.suffix == ".png"

    def test_output_dir_created_if_missing(self, tmp_path):
        charts_dir = tmp_path / "subdir" / "charts"
        assert not charts_dir.exists()
        generate_charts(_make_series(), charts_dir)
        assert charts_dir.exists()

    def test_minimum_series_two_prices(self, tmp_path):
        series = _make_series(n=2)
        generate_charts(series, tmp_path)
        assert (tmp_path / "price_series.png").exists()
        assert (tmp_path / "drawdown.png").exists()


# ---------------------------------------------------------------------------
# Funciones individuales
# ---------------------------------------------------------------------------


class TestPlotPriceSeries:
    def test_file_created(self, tmp_path):
        series = _make_series()
        path = plot_price_series(series.dates(), series.closes(), "TEST", tmp_path)
        assert path.exists()
        assert path.name == "price_series.png"

    def test_returns_path_object(self, tmp_path):
        from pathlib import Path

        series = _make_series()
        path = plot_price_series(series.dates(), series.closes(), "TEST", tmp_path)
        assert isinstance(path, Path)


class TestPlotDailyReturns:
    def test_file_created(self, tmp_path):
        from luzia_finance.analytics.risk_metrics import compute_returns

        series = _make_series()
        closes = series.closes()
        returns = compute_returns(closes)
        path = plot_daily_returns(series.dates()[1:], returns, "TEST", tmp_path)
        assert path.exists()
        assert path.name == "daily_returns.png"


class TestPlotDrawdown:
    def test_file_created(self, tmp_path):
        series = _make_series()
        path = plot_drawdown(series.dates(), series.closes(), "TEST", tmp_path)
        assert path.exists()
        assert path.name == "drawdown.png"

    def test_monotonic_up_series(self, tmp_path):
        series = _make_series(n=10)
        path = plot_drawdown(series.dates(), series.closes(), "TEST", tmp_path)
        assert path.exists()
