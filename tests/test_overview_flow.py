"""Tests de la orquestacion del turno de overview (Etapa 6)."""

from luzia_finance.agents.schemas import ToolResult
from luzia_finance.news.context_builder import NewsItem
from luzia_finance.overview.schema import OverviewResult
from luzia_finance.ui import overview_flow
from luzia_finance.ui.overview_flow import process_overview_turn


def _ov(ticker="NVDA", period="1m"):
    return OverviewResult(
        ticker=ticker,
        company_name=f"{ticker} Corp",
        last_price=100.0,
        price_date="2024-01-02",
        price_type="último cierre disponible",
        recent_change_pct=2.0,
        period=period,
        price_series=None,
        news_items=[
            NewsItem("NEWS_01", ticker, "T", "P", "2024-01-01", "http://x", "s", "yf")
        ],
        llm_summary="Hechos: [NEWS_01].",
        limitations=["lim"],
        llm_available=True,
    )


class TestNonOverview:
    def test_educational_returns_none(self):
        t = process_overview_turn(
            "Que es el VaR?",
            has_active_result=False,
            has_active_comparison=False,
            active_overview_result=None,
            overview_ticker=None,
            overview_period=None,
        )
        assert t is None

    def test_switch_to_comparison_returns_none(self):
        # Con overview activo, pedir comparacion no es turno de overview.
        t = process_overview_turn(
            "Ahora compara Nvidia con AMD en 2 anos",
            has_active_result=False,
            has_active_comparison=False,
            active_overview_result=_ov(),
            overview_ticker="NVDA",
            overview_period="1m",
        )
        assert t is None


class TestNewOverview:
    def test_executes_build_overview(self, monkeypatch):
        produced = _ov()

        def _fake(plan, on_progress=None):
            return [
                ToolResult(tool_name="resolve_assets", success=True),
                ToolResult(
                    tool_name="build_market_overview", success=True, data=produced
                ),
                ToolResult(tool_name="render_charts", success=True),
            ]

        monkeypatch.setattr(overview_flow, "execute_plan", _fake)
        t = process_overview_turn(
            "Como va Nvidia?",
            has_active_result=False,
            has_active_comparison=False,
            active_overview_result=None,
            overview_ticker=None,
            overview_period=None,
        )
        assert t is not None
        assert t.ran_tools is True
        assert t.overview_result is produced
        assert t.ticker == "NVDA"
        assert t.period == "1m"

    def test_build_failure_error(self, monkeypatch):
        monkeypatch.setattr(
            overview_flow,
            "execute_plan",
            lambda plan, on_progress=None: [
                ToolResult(tool_name="resolve_assets", success=True),
                ToolResult(
                    tool_name="build_market_overview", success=False, error="boom"
                ),
            ],
        )
        t = process_overview_turn(
            "Como va Nvidia?",
            has_active_result=False,
            has_active_comparison=False,
            active_overview_result=None,
            overview_ticker=None,
            overview_period=None,
        )
        assert t.is_error is True


class TestIncremental:
    def test_period_change_reexecutes(self, monkeypatch):
        produced = _ov(period="3m")

        def _fake(plan, on_progress=None):
            assert plan.period == "3m"
            return [
                ToolResult(tool_name="resolve_assets", success=True),
                ToolResult(
                    tool_name="build_market_overview", success=True, data=produced
                ),
                ToolResult(tool_name="render_charts", success=True),
            ]

        monkeypatch.setattr(overview_flow, "execute_plan", _fake)
        t = process_overview_turn(
            "Muestrame los ultimos 3 meses",
            has_active_result=False,
            has_active_comparison=False,
            active_overview_result=_ov(),
            overview_ticker="NVDA",
            overview_period="1m",
        )
        assert t is not None
        assert t.period == "3m"
        assert t.ran_tools is True

    def test_news_only_reuses_context(self, monkeypatch):
        items = [
            NewsItem("NEWS_01", "NVDA", "T1", "P", "2024-01-01", "http://x", "s", "yf")
        ]

        def _fake(plan, on_progress=None):
            return [
                ToolResult(
                    tool_name="get_recent_news",
                    success=True,
                    data={"news_items": items},
                ),
                ToolResult(
                    tool_name="interpret_news",
                    success=True,
                    data={"summary": "Sintesis [NEWS_01]."},
                ),
            ]

        monkeypatch.setattr(overview_flow, "execute_plan", _fake)
        t = process_overview_turn(
            "Resume solo las noticias",
            has_active_result=False,
            has_active_comparison=False,
            active_overview_result=_ov(),
            overview_ticker="NVDA",
            overview_period="1m",
        )
        assert t is not None
        assert t.news_only is True
        assert "[NEWS_01]" in t.response
