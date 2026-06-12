"""Tests de la orquestacion del turno de comparacion para la UI (Etapa 5)."""

from luzia_finance.agents.schemas import ToolResult
from luzia_finance.comparison.schema import AssetComparison, ComparisonResult
from luzia_finance.ui import comparison_flow
from luzia_finance.ui.comparison_flow import join_tickers, process_comparison_turn


class TestJoinTickers:
    def test_two(self):
        assert join_tickers(["TSLA", "AAPL"]) == "TSLA y AAPL"

    def test_three(self):
        assert join_tickers(["TSLA", "AAPL", "NVDA"]) == "TSLA, AAPL y NVDA"

    def test_four(self):
        assert (
            join_tickers(["TSLA", "AAPL", "NVDA", "MSFT"]) == "TSLA, AAPL, NVDA y MSFT"
        )

    def test_one(self):
        assert join_tickers(["TSLA"]) == "TSLA"


def _result(tickers=("TSLA", "AAPL"), chart_types=None) -> ComparisonResult:
    assets = [
        AssetComparison(
            ticker=t,
            name=f"{t} Inc.",
            dates=["2024-01-01", "2024-01-02", "2024-01-03"],
            closes_base100=[100.0, 101.0 + i, 102.0 + i],
            total_return_pct=2.0 + i,
            annualized_volatility_pct=20.0 + i,
            max_drawdown_pct=-3.0 - i,
            annualized_return_pct=5.0 + i,
            var_95_daily_pct=-2.0 - i,
        )
        for i, t in enumerate(tickers)
    ]
    return ComparisonResult(
        assets=assets,
        period="2y",
        sessions_count=3,
        warning=None,
        generated_at="2024-06-11T10:00:00Z",
        requested_period="2y",
        effective_period="2y",
        common_start_date="2024-01-01",
        common_end_date="2024-01-03",
        available_sessions=3,
        chart_types=list(
            chart_types or ["normalized_price", "bar_metrics", "drawdown"]
        ),
    )


class TestNonComparison:
    def test_educational_returns_none(self):
        turn = process_comparison_turn(
            "Que es el VaR?",
            has_active_result=False,
            active_comparison_result=None,
            assets=[],
            period=None,
            chart_types=[],
        )
        assert turn is None


class TestChartOnly:
    def test_chart_only_reuses_result_without_tools(self, monkeypatch):
        called = {"n": 0}

        def _fail(*a, **k):
            called["n"] += 1
            raise AssertionError("execute_plan no debe llamarse en cambio de grafico")

        monkeypatch.setattr(comparison_flow, "execute_plan", _fail)
        active = _result()
        turn = process_comparison_turn(
            "Ahora muestrame solo el drawdown",
            has_active_result=False,
            active_comparison_result=active,
            assets=["TSLA", "AAPL"],
            period="2y",
            chart_types=["normalized_price", "bar_metrics", "drawdown"],
        )
        assert turn is not None
        assert turn.ran_tools is False
        assert turn.chart_types == ["drawdown"]
        assert turn.comparison_result is active
        assert called["n"] == 0


class TestMetricQuestion:
    def test_metric_question_answers_from_context(self, monkeypatch):
        monkeypatch.setattr(
            comparison_flow,
            "execute_plan",
            lambda *a, **k: (_ for _ in ()).throw(AssertionError("no tools")),
        )
        active = _result()
        turn = process_comparison_turn(
            "Cual ha tenido mayor volatilidad?",
            has_active_result=False,
            active_comparison_result=active,
            assets=["TSLA", "AAPL"],
            period="2y",
            chart_types=["normalized_price"],
        )
        assert turn is not None
        assert turn.ran_tools is False
        # AAPL tiene mayor volatilidad (21.0 > 20.0)
        assert "AAPL" in turn.response


class TestExecution:
    def test_new_comparison_executes_plan(self, monkeypatch):
        produced = _result(("AMD", "NVDA"))

        def _fake_execute(plan, on_progress=None):
            return [
                ToolResult(tool_name="resolve_assets", success=True),
                ToolResult(tool_name="compare_assets", success=True, data=produced),
                ToolResult(tool_name="render_charts", success=True),
            ]

        monkeypatch.setattr(comparison_flow, "execute_plan", _fake_execute)
        turn = process_comparison_turn(
            "Compara AMD y Nvidia en 2y",
            has_active_result=False,
            active_comparison_result=None,
            assets=[],
            period=None,
            chart_types=[],
        )
        assert turn is not None
        assert turn.ran_tools is True
        assert turn.comparison_result is produced
        assert set(turn.assets) == {"AMD", "NVDA"}

    def test_compare_failure_returns_error(self, monkeypatch):
        def _fake_execute(plan, on_progress=None):
            return [
                ToolResult(tool_name="resolve_assets", success=True),
                ToolResult(
                    tool_name="compare_assets", success=False, error="sin datos"
                ),
            ]

        monkeypatch.setattr(comparison_flow, "execute_plan", _fake_execute)
        turn = process_comparison_turn(
            "Compara AMD y Nvidia en 2y",
            has_active_result=False,
            active_comparison_result=None,
            assets=[],
            period=None,
            chart_types=[],
        )
        assert turn is not None
        assert turn.is_error is True
        assert turn.response_type == "error"

    def test_add_asset_executes(self, monkeypatch):
        produced = _result(("TSLA", "AAPL", "NVDA"))

        def _fake_execute(plan, on_progress=None):
            assert set(plan.assets) == {"TSLA", "AAPL", "NVDA"}
            return [
                ToolResult(tool_name="resolve_assets", success=True),
                ToolResult(tool_name="compare_assets", success=True, data=produced),
                ToolResult(tool_name="render_charts", success=True),
            ]

        monkeypatch.setattr(comparison_flow, "execute_plan", _fake_execute)
        turn = process_comparison_turn(
            "Anade Nvidia",
            has_active_result=False,
            active_comparison_result=_result(),
            assets=["TSLA", "AAPL"],
            period="2y",
            chart_types=["normalized_price", "bar_metrics", "drawdown"],
        )
        assert turn is not None
        assert turn.ran_tools is True
        assert set(turn.assets) == {"TSLA", "AAPL", "NVDA"}
