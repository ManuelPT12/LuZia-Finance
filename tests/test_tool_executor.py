"""Tests para el ToolExecutor y el ToolRegistry."""

from luzia_finance.agents import tools as tools_mod
from luzia_finance.agents.schemas import (
    REGISTERED_TOOLS,
    Plan,
    ProgressEvent,
    ToolCall,
    ToolResult,
)
from luzia_finance.agents.tool_executor import execute_plan
from luzia_finance.agents.tools import TOOL_REGISTRY, get_tool


# ---------------------------------------------------------------------------
# Registro
# ---------------------------------------------------------------------------


class TestRegistry:
    def test_registry_covers_all_registered_tools(self):
        assert set(TOOL_REGISTRY.keys()) == set(REGISTERED_TOOLS)

    def test_registry_has_ten_tools(self):
        assert len(TOOL_REGISTRY) == 10

    def test_get_tool_returns_callable(self):
        assert callable(get_tool("resolve_assets"))

    def test_get_tool_unknown_returns_none(self):
        assert get_tool("nonexistent") is None


# ---------------------------------------------------------------------------
# Adaptadores: validacion de argumentos (sin red)
# ---------------------------------------------------------------------------


class TestAdapterValidation:
    def test_resolve_assets_empty_fails(self):
        result = TOOL_REGISTRY["resolve_assets"]({"tickers": []})
        assert result.success is False

    def test_resolve_assets_valid(self):
        result = TOOL_REGISTRY["resolve_assets"]({"tickers": ["AAPL", "MSFT"]})
        assert result.success is True
        assert len(result.data["assets"]) == 2
        assert result.data["assets"][0]["ticker"] == "AAPL"

    def test_get_current_price_missing_ticker_fails(self):
        result = TOOL_REGISTRY["get_current_price"]({})
        assert result.success is False

    def test_analyze_asset_missing_args_fails(self):
        result = TOOL_REGISTRY["analyze_asset"]({"ticker": "AAPL"})
        assert result.success is False

    def test_compare_assets_one_ticker_fails(self):
        result = TOOL_REGISTRY["compare_assets"]({"tickers": ["AAPL"], "period": "1y"})
        assert result.success is False

    def test_get_recent_news_missing_ticker_fails(self):
        result = TOOL_REGISTRY["get_recent_news"]({})
        assert result.success is False

    def test_render_charts_filters_invalid(self):
        result = TOOL_REGISTRY["render_charts"](
            {"chart_types": ["price_line", "no_existe"]}
        )
        assert result.success is True
        assert result.data["chart_types"] == ["price_line"]


# ---------------------------------------------------------------------------
# Adaptadores diferidos
# ---------------------------------------------------------------------------


class TestDeferredTools:
    def test_get_sec_evidence_deferred(self):
        result = TOOL_REGISTRY["get_sec_evidence"]({"ticker": "AAPL"})
        assert result.success is False
        assert "pendiente" in result.error.lower()


class TestActivatedTools:
    def test_interpret_news_requires_items(self):
        # Ahora es real: sin noticias devuelve fallo controlado, no "pendiente".
        result = TOOL_REGISTRY["interpret_news"]({"ticker": "AAPL"})
        assert result.success is False
        assert "noticias" in result.error.lower()

    def test_build_market_overview_requires_ticker(self):
        result = TOOL_REGISTRY["build_market_overview"]({})
        assert result.success is False

    def test_screen_assets_requires_universe_and_criterion(self):
        result = TOOL_REGISTRY["screen_assets"]({})
        assert result.success is False
        assert "universo" in result.error.lower() or "criterio" in result.error.lower()


# ---------------------------------------------------------------------------
# Executor: orquestacion con adaptadores simulados
# ---------------------------------------------------------------------------


def _ok(name):
    def _adapter(_args):
        return ToolResult(tool_name=name, success=True, data={"ran": name})

    return _adapter


def _fail(name):
    def _adapter(_args):
        return ToolResult(tool_name=name, success=False, error="boom")

    return _adapter


class TestExecutor:
    def test_runs_all_tools_on_success(self, monkeypatch):
        monkeypatch.setitem(
            tools_mod.TOOL_REGISTRY, "resolve_assets", _ok("resolve_assets")
        )
        monkeypatch.setitem(
            tools_mod.TOOL_REGISTRY, "get_current_price", _ok("get_current_price")
        )
        plan = Plan(
            intent="current_price",
            tools=[
                ToolCall(name="resolve_assets"),
                ToolCall(name="get_current_price"),
            ],
        )
        results = execute_plan(plan)
        assert len(results) == 2
        assert all(r.success for r in results)

    def test_critical_failure_aborts(self, monkeypatch):
        monkeypatch.setitem(
            tools_mod.TOOL_REGISTRY, "resolve_assets", _fail("resolve_assets")
        )
        monkeypatch.setitem(
            tools_mod.TOOL_REGISTRY, "analyze_asset", _ok("analyze_asset")
        )
        plan = Plan(
            intent="company_analysis",
            tools=[
                ToolCall(name="resolve_assets", critical=True),
                ToolCall(name="analyze_asset", critical=True),
            ],
        )
        results = execute_plan(plan)
        assert len(results) == 1
        assert results[0].success is False

    def test_non_critical_failure_continues(self, monkeypatch):
        monkeypatch.setitem(
            tools_mod.TOOL_REGISTRY, "resolve_assets", _ok("resolve_assets")
        )
        monkeypatch.setitem(
            tools_mod.TOOL_REGISTRY, "interpret_news", _fail("interpret_news")
        )
        monkeypatch.setitem(
            tools_mod.TOOL_REGISTRY, "get_recent_news", _ok("get_recent_news")
        )
        plan = Plan(
            intent="news",
            tools=[
                ToolCall(name="resolve_assets", critical=True),
                ToolCall(name="interpret_news", critical=False),
                ToolCall(name="get_recent_news", critical=True),
            ],
        )
        results = execute_plan(plan)
        assert len(results) == 3
        assert results[1].success is False
        assert results[2].success is True

    def test_progress_events_emitted(self, monkeypatch):
        monkeypatch.setitem(
            tools_mod.TOOL_REGISTRY, "resolve_assets", _ok("resolve_assets")
        )
        events: list[ProgressEvent] = []
        plan = Plan(intent="current_price", tools=[ToolCall(name="resolve_assets")])
        execute_plan(plan, on_progress=events.append)
        assert any(e.status == "running" for e in events)
        assert any(e.status == "success" for e in events)

    def test_adapter_exception_is_caught(self, monkeypatch):
        def _boom(_args):
            raise RuntimeError("kaboom")

        monkeypatch.setitem(tools_mod.TOOL_REGISTRY, "resolve_assets", _boom)
        plan = Plan(
            intent="current_price",
            tools=[ToolCall(name="resolve_assets", critical=False)],
        )
        results = execute_plan(plan)
        assert results[0].success is False
        assert "kaboom" in results[0].error

    def test_empty_plan_returns_empty(self):
        plan = Plan(intent="educational")
        assert execute_plan(plan) == []
