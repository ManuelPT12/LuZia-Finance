"""Tests para el modulo comparison: schema, service y report."""

from unittest.mock import MagicMock, patch

from luzia_finance.comparison.report import generate_comparison_zip, _build_markdown
from luzia_finance.comparison.schema import AssetComparison, ComparisonResult
from luzia_finance.comparison.service import (
    MIN_SESSIONS,
    WARN_SESSIONS,
    ComparisonError,
    _max_drawdown_pct,
    _to_base100,
    run_comparison,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_record(date: str, close: float) -> MagicMock:
    r = MagicMock()
    r.date = date
    r.close = close
    return r


def _make_series(dates: list[str], closes: list[float], ticker: str = "X") -> MagicMock:
    records = [_make_record(d, c) for d, c in zip(dates, closes)]
    series = MagicMock()
    series.ticker = ticker
    series.records = records
    series.is_empty.return_value = False
    series.dates.return_value = dates
    return series


def _make_asset_info(ticker: str, name: str = "Test Corp") -> MagicMock:
    info = MagicMock()
    info.ticker = ticker
    info.name = name
    return info


DATES_A = [f"2024-01-{i:02d}" for i in range(1, 31)]
DATES_B = [f"2024-01-{i:02d}" for i in range(1, 31)]
CLOSES_A = [100.0 + i for i in range(30)]
CLOSES_B = [200.0 - i * 0.5 for i in range(30)]


# ---------------------------------------------------------------------------
# TestHelpers
# ---------------------------------------------------------------------------


class TestToBase100:
    def test_basic(self):
        result = _to_base100([200.0, 210.0, 190.0])
        assert result[0] == 100.0
        assert abs(result[1] - 105.0) < 1e-6
        assert abs(result[2] - 95.0) < 1e-6

    def test_already_100(self):
        result = _to_base100([100.0, 110.0])
        assert result[0] == 100.0
        assert abs(result[1] - 110.0) < 1e-9

    def test_single_element(self):
        result = _to_base100([50.0])
        assert result == [100.0]

    def test_empty(self):
        assert _to_base100([]) == []

    def test_zero_base_returns_copy(self):
        closes = [0.0, 10.0, 20.0]
        result = _to_base100(closes)
        assert result == closes


class TestMaxDrawdownPct:
    def test_flat(self):
        assert _max_drawdown_pct([100.0, 100.0, 100.0]) == 0.0

    def test_monotonic_up(self):
        assert _max_drawdown_pct([100.0, 110.0, 120.0]) == 0.0

    def test_monotonic_down(self):
        dd = _max_drawdown_pct([100.0, 90.0, 80.0])
        assert dd < 0
        assert abs(dd - (-20.0)) < 1e-6

    def test_v_shape(self):
        # Falls from 100 to 50, then recovers to 120
        dd = _max_drawdown_pct([100.0, 50.0, 120.0])
        assert abs(dd - (-50.0)) < 1e-6

    def test_short_series(self):
        assert _max_drawdown_pct([100.0]) == 0.0

    def test_empty(self):
        assert _max_drawdown_pct([]) == 0.0


# ---------------------------------------------------------------------------
# TestRunComparison
# ---------------------------------------------------------------------------


class TestRunComparison:
    def _patch(self, series_by_ticker: dict, names: dict | None = None):
        if names is None:
            names = {t: f"{t} Corp" for t in series_by_ticker}

        def _get_prices(ticker, period):
            return series_by_ticker.get(ticker)

        def _resolve(ticker):
            return _make_asset_info(ticker, names.get(ticker, ticker))

        return (
            patch(
                "luzia_finance.comparison.service.get_prices", side_effect=_get_prices
            ),
            patch(
                "luzia_finance.comparison.service.resolve_ticker", side_effect=_resolve
            ),
        )

    def test_raises_with_one_ticker(self):
        p1, p2 = self._patch({"AAPL": MagicMock()})
        with p1, p2:
            try:
                run_comparison(["AAPL"])
                assert False, "should have raised"
            except ComparisonError:
                pass

    def test_raises_when_series_empty(self):
        empty = MagicMock()
        empty.is_empty.return_value = True
        p1, p2 = self._patch({"AAPL": empty, "MSFT": empty})
        with p1, p2:
            try:
                run_comparison(["AAPL", "MSFT"])
                assert False
            except ComparisonError:
                pass

    def test_raises_when_no_common_dates(self):
        s1 = _make_series(["2024-01-01", "2024-01-02"], [100.0, 101.0], "AAPL")
        s2 = _make_series(["2024-02-01", "2024-02-02"], [200.0, 201.0], "MSFT")
        p1, p2 = self._patch({"AAPL": s1, "MSFT": s2})
        with p1, p2:
            try:
                run_comparison(["AAPL", "MSFT"])
                assert False
            except ComparisonError as exc:
                assert "sesiones comunes" in str(exc).lower()

    def test_warning_when_few_sessions(self):
        dates = [f"2024-01-{i:02d}" for i in range(1, MIN_SESSIONS + 2)]
        closes = [100.0 + i for i in range(len(dates))]
        s1 = _make_series(dates, closes, "AAPL")
        s2 = _make_series(dates, closes, "MSFT")
        p1, p2 = self._patch({"AAPL": s1, "MSFT": s2})
        with p1, p2:
            result = run_comparison(["AAPL", "MSFT"])
        assert result.warning is not None
        assert result.sessions_count < WARN_SESSIONS

    def test_no_warning_when_enough_sessions(self):
        dates = [
            f"2024-{i // 28 + 1:02d}-{i % 28 + 1:02d}" for i in range(WARN_SESSIONS)
        ]
        closes = [100.0 + i for i in range(WARN_SESSIONS)]
        s1 = _make_series(dates, closes, "AAPL")
        s2 = _make_series(dates, closes, "MSFT")
        p1, p2 = self._patch({"AAPL": s1, "MSFT": s2})
        with p1, p2:
            result = run_comparison(["AAPL", "MSFT"])
        assert result.warning is None

    def test_base100_starts_at_100(self):
        s1 = _make_series(DATES_A, CLOSES_A, "AAPL")
        s2 = _make_series(DATES_B, CLOSES_B, "MSFT")
        p1, p2 = self._patch({"AAPL": s1, "MSFT": s2})
        with p1, p2:
            result = run_comparison(["AAPL", "MSFT"])
        for asset in result.assets:
            assert asset.closes_base100[0] == 100.0

    def test_total_return_calculation(self):
        dates = [f"2024-01-{i:02d}" for i in range(1, 31)]
        closes = [100.0] * 15 + [150.0] * 15
        s1 = _make_series(dates, closes, "AAPL")
        s2 = _make_series(dates, closes, "MSFT")
        p1, p2 = self._patch({"AAPL": s1, "MSFT": s2})
        with p1, p2:
            result = run_comparison(["AAPL", "MSFT"])
        for asset in result.assets:
            assert abs(asset.total_return_pct - 50.0) < 0.01

    def test_result_has_correct_tickers(self):
        s1 = _make_series(DATES_A, CLOSES_A, "AAPL")
        s2 = _make_series(DATES_B, CLOSES_B, "MSFT")
        p1, p2 = self._patch({"AAPL": s1, "MSFT": s2})
        with p1, p2:
            result = run_comparison(["AAPL", "MSFT"])
        found_tickers = {a.ticker for a in result.assets}
        assert found_tickers == {"AAPL", "MSFT"}

    def test_three_assets(self):
        s1 = _make_series(DATES_A, CLOSES_A, "AAPL")
        s2 = _make_series(DATES_A, CLOSES_B, "MSFT")
        s3 = _make_series(DATES_A, [150.0 + i for i in range(30)], "NVDA")
        p1, p2 = self._patch({"AAPL": s1, "MSFT": s2, "NVDA": s3})
        with p1, p2:
            result = run_comparison(["AAPL", "MSFT", "NVDA"])
        assert len(result.assets) == 3

    def test_period_adjusted_when_history_shorter(self):
        # Solo ~30 dias de datos pero se solicitan 10 años.
        s1 = _make_series(DATES_A, CLOSES_A, "AAPL")
        s2 = _make_series(DATES_A, CLOSES_B, "MSFT")
        p1, p2 = self._patch({"AAPL": s1, "MSFT": s2})
        with p1, p2:
            result = run_comparison(["AAPL", "MSFT"], period="10y")
        assert result.period_adjusted is True
        assert result.period_warning is not None
        assert result.requested_period == "10y"
        assert result.effective_period != "10y"
        assert result.common_start_date == DATES_A[0]
        assert result.common_end_date == DATES_A[-1]

    def test_period_not_adjusted_when_fits(self):
        dates = [
            f"2024-{i // 28 + 1:02d}-{i % 28 + 1:02d}" for i in range(WARN_SESSIONS)
        ]
        closes = [100.0 + i for i in range(WARN_SESSIONS)]
        s1 = _make_series(dates, closes, "AAPL")
        s2 = _make_series(dates, closes, "MSFT")
        p1, p2 = self._patch({"AAPL": s1, "MSFT": s2})
        with p1, p2:
            result = run_comparison(["AAPL", "MSFT"], period="1m")
        assert result.period_adjusted is False

    def test_var_computed(self):
        s1 = _make_series(DATES_A, CLOSES_A, "AAPL")
        s2 = _make_series(DATES_A, CLOSES_B, "MSFT")
        p1, p2 = self._patch({"AAPL": s1, "MSFT": s2})
        with p1, p2:
            result = run_comparison(["AAPL", "MSFT"])
        for a in result.assets:
            assert isinstance(a.var_95_daily_pct, float)
            assert isinstance(a.annualized_return_pct, float)

    def test_partial_failure_skips_ticker(self):
        empty = MagicMock()
        empty.is_empty.return_value = True
        s1 = _make_series(DATES_A, CLOSES_A, "AAPL")
        s2 = _make_series(DATES_A, CLOSES_B, "MSFT")
        p1, p2 = self._patch({"AAPL": s1, "MSFT": s2, "NVDA": empty})
        with p1, p2:
            result = run_comparison(["AAPL", "MSFT", "NVDA"])
        assert len(result.assets) == 2
        assert "NVDA" in result.skipped_tickers
        assert result.warning is not None

    def test_partial_failure_raises_when_under_two(self):
        empty = MagicMock()
        empty.is_empty.return_value = True
        s1 = _make_series(DATES_A, CLOSES_A, "AAPL")
        p1, p2 = self._patch({"AAPL": s1, "MSFT": empty})
        with p1, p2:
            try:
                run_comparison(["AAPL", "MSFT"])
                assert False
            except ComparisonError:
                pass

    def test_more_than_four_assets_raises(self):
        series = {
            t: _make_series(DATES_A, CLOSES_A, t) for t in ["A", "B", "C", "D", "E"]
        }
        p1, p2 = self._patch(series)
        with p1, p2:
            try:
                run_comparison(["A", "B", "C", "D", "E"])
                assert False
            except ComparisonError as exc:
                assert "maximo" in str(exc).lower()


class TestSummarizeMetric:
    def test_volatility_picks_highest(self):
        from luzia_finance.comparison.service import summarize_metric

        result = _make_comparison_result()
        msg = summarize_metric(result, "volatility")
        assert "AAPL" in msg  # 22.5 > 18.3

    def test_return_picks_highest(self):
        from luzia_finance.comparison.service import summarize_metric

        result = _make_comparison_result()
        msg = summarize_metric(result, "return")
        assert "AAPL" in msg  # +5 > -4

    def test_drawdown_picks_worst(self):
        from luzia_finance.comparison.service import summarize_metric

        result = _make_comparison_result()
        msg = summarize_metric(result, "drawdown")
        assert "MSFT" in msg  # -4.0 < -3.1


# ---------------------------------------------------------------------------
# TestComparisonReport
# ---------------------------------------------------------------------------


def _make_comparison_result() -> ComparisonResult:
    asset1 = AssetComparison(
        ticker="AAPL",
        name="Apple Inc.",
        dates=["2024-01-01", "2024-01-02", "2024-01-03"],
        closes_base100=[100.0, 102.0, 105.0],
        total_return_pct=5.0,
        annualized_volatility_pct=22.5,
        max_drawdown_pct=-3.1,
    )
    asset2 = AssetComparison(
        ticker="MSFT",
        name="Microsoft Corp.",
        dates=["2024-01-01", "2024-01-02", "2024-01-03"],
        closes_base100=[100.0, 98.0, 96.0],
        total_return_pct=-4.0,
        annualized_volatility_pct=18.3,
        max_drawdown_pct=-4.0,
    )
    return ComparisonResult(
        assets=[asset1, asset2],
        period="1y",
        sessions_count=3,
        warning="Solo hay 3 sesiones comunes.",
        generated_at="2024-06-11T10:00:00Z",
    )


class TestComparisonReport:
    def test_zip_is_bytes(self):
        result = _make_comparison_result()
        data = generate_comparison_zip(result)
        assert isinstance(data, bytes)
        assert len(data) > 0

    def test_zip_contains_markdown(self):
        import zipfile
        import io

        result = _make_comparison_result()
        data = generate_comparison_zip(result)
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
        assert "comparison_report.md" in names

    def test_zip_contains_csvs_for_each_asset(self):
        import zipfile
        import io

        result = _make_comparison_result()
        data = generate_comparison_zip(result)
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            names = zf.namelist()
        assert "AAPL_base100.csv" in names
        assert "MSFT_base100.csv" in names

    def test_markdown_has_metric_table(self):
        result = _make_comparison_result()
        md = _build_markdown(result)
        assert "AAPL" in md
        assert "MSFT" in md
        assert "Retorno total" in md
        assert "Volatilidad" in md

    def test_markdown_has_disclaimer(self):
        result = _make_comparison_result()
        md = _build_markdown(result)
        assert "asesoramiento financiero" in md.lower()

    def test_markdown_includes_warning(self):
        result = _make_comparison_result()
        md = _build_markdown(result)
        assert "3 sesiones" in md

    def test_csv_has_header_and_rows(self):
        import zipfile
        import io

        result = _make_comparison_result()
        data = generate_comparison_zip(result)
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            csv_content = zf.read("AAPL_base100.csv").decode("utf-8")
        lines = csv_content.strip().splitlines()
        assert lines[0] == "date,close_base100"
        assert len(lines) == 4  # header + 3 rows
