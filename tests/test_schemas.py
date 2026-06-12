"""Tests para los schemas Pydantic del pipeline agentico."""

import pytest
from pydantic import ValidationError

from luzia_finance.agents.schemas import (
    REGISTERED_TOOLS,
    VALID_CHART_TYPES,
    VALID_INTENTS,
    Plan,
    ProgressEvent,
    ReviewerResult,
    ToolCall,
    ToolResult,
)


# ---------------------------------------------------------------------------
# ToolCall
# ---------------------------------------------------------------------------


class TestToolCall:
    def test_valid_creation(self):
        tc = ToolCall(name="analyze_asset", args={"ticker": "AAPL"})
        assert tc.name == "analyze_asset"
        assert tc.args == {"ticker": "AAPL"}
        assert tc.critical is True

    def test_args_defaults_to_empty_dict(self):
        tc = ToolCall(name="get_current_price")
        assert tc.args == {}

    def test_critical_defaults_to_true(self):
        tc = ToolCall(name="resolve_assets")
        assert tc.critical is True

    def test_critical_can_be_false(self):
        tc = ToolCall(name="render_charts", critical=False)
        assert tc.critical is False

    def test_invalid_tool_name_raises(self):
        with pytest.raises(ValidationError):
            ToolCall(name="nonexistent_tool")

    def test_all_registered_tools_are_valid(self):
        for tool in REGISTERED_TOOLS:
            tc = ToolCall(name=tool)  # type: ignore[arg-type]
            assert tc.name == tool


# ---------------------------------------------------------------------------
# ToolResult
# ---------------------------------------------------------------------------


class TestToolResult:
    def test_success_result(self):
        tr = ToolResult(tool_name="analyze_asset", success=True, data={"key": "val"})
        assert tr.success is True
        assert tr.error is None
        assert tr.data == {"key": "val"}

    def test_failure_result(self):
        tr = ToolResult(tool_name="analyze_asset", success=False, error="timeout")
        assert tr.success is False
        assert tr.error == "timeout"
        assert tr.data is None

    def test_fetched_at_auto_set(self):
        tr = ToolResult(tool_name="analyze_asset", success=True)
        assert tr.fetched_at.endswith("Z")
        assert "T" in tr.fetched_at

    def test_source_defaults_to_empty(self):
        tr = ToolResult(tool_name="get_current_price", success=True)
        assert tr.source == ""

    def test_invalid_tool_name_raises(self):
        with pytest.raises(ValidationError):
            ToolResult(tool_name="bad_tool", success=True)


# ---------------------------------------------------------------------------
# ProgressEvent
# ---------------------------------------------------------------------------


class TestProgressEvent:
    def test_valid_creation(self):
        ev = ProgressEvent(stage="fetch", message="Obteniendo datos")
        assert ev.stage == "fetch"
        assert ev.status == "running"
        assert ev.tool_name == ""

    def test_invalid_status_raises(self):
        with pytest.raises(ValidationError):
            ProgressEvent(stage="x", message="y", status="unknown")  # type: ignore[arg-type]

    def test_all_valid_statuses(self):
        for status in ("pending", "running", "success", "warning", "error"):
            ev = ProgressEvent(stage="s", message="m", status=status)  # type: ignore[arg-type]
            assert ev.status == status

    def test_timestamp_auto_set(self):
        ev = ProgressEvent(stage="s", message="m")
        assert ev.timestamp.endswith("Z")

    def test_tool_name_optional(self):
        ev = ProgressEvent(stage="s", message="m", tool_name="analyze_asset")
        assert ev.tool_name == "analyze_asset"


# ---------------------------------------------------------------------------
# Plan
# ---------------------------------------------------------------------------


class TestPlan:
    def test_minimal_valid_plan(self):
        plan = Plan(intent="educational")
        assert plan.intent == "educational"
        assert plan.assets == []
        assert plan.tools == []
        assert plan.chart_types == []
        assert plan.requires_news is False
        assert plan.requires_rag is False
        assert plan.requires_screener is False
        assert plan.top_n == 5
        assert plan.context_update is False
        assert plan.clarification_needed is None
        assert plan.period is None
        assert plan.universe is None
        assert plan.criterion is None

    def test_invalid_intent_raises(self):
        with pytest.raises(ValidationError):
            Plan(intent="buy_signal")  # type: ignore[arg-type]

    def test_top_n_too_high_raises(self):
        with pytest.raises(ValidationError):
            Plan(intent="screener", top_n=11)

    def test_top_n_zero_raises(self):
        with pytest.raises(ValidationError):
            Plan(intent="screener", top_n=0)

    def test_top_n_boundary_values(self):
        assert Plan(intent="screener", top_n=1).top_n == 1
        assert Plan(intent="screener", top_n=10).top_n == 10

    def test_invalid_chart_type_raises(self):
        with pytest.raises(ValidationError):
            Plan(intent="company_analysis", chart_types=["bar_chart_xyz"])  # type: ignore[list-item]

    def test_valid_chart_types(self):
        plan = Plan(
            intent="company_analysis",
            chart_types=["price_line", "drawdown"],
        )
        assert "price_line" in plan.chart_types

    def test_tools_list_of_toolcalls(self):
        plan = Plan(
            intent="company_analysis",
            assets=["AAPL"],
            tools=[ToolCall(name="analyze_asset", args={"ticker": "AAPL"})],
        )
        assert plan.tools[0].name == "analyze_asset"

    def test_screener_fields(self):
        plan = Plan(
            intent="screener",
            requires_screener=True,
            universe="technology_demo",
            criterion="historical_return",
            top_n=7,
        )
        assert plan.requires_screener is True
        assert plan.criterion == "historical_return"
        assert plan.top_n == 7

    def test_invalid_criterion_raises(self):
        with pytest.raises(ValidationError):
            Plan(intent="screener", criterion="best_stocks")  # type: ignore[arg-type]

    def test_guardrail_intent(self):
        plan = Plan(intent="guardrail")
        assert plan.intent == "guardrail"

    def test_clarification_needed(self):
        plan = Plan(
            intent="company_analysis", clarification_needed="Que periodo deseas?"
        )
        assert plan.clarification_needed == "Que periodo deseas?"


# ---------------------------------------------------------------------------
# ReviewerResult
# ---------------------------------------------------------------------------


class TestReviewerResult:
    def test_approved_empty_issues(self):
        r = ReviewerResult(approved=True)
        assert r.approved is True
        assert r.issues == []
        assert r.missing_disclaimers == []
        assert r.unsupported_claims == []
        assert r.forbidden_advice == []
        assert r.source_mismatches == []
        assert r.corrected_answer == ""

    def test_rejected_with_issues(self):
        r = ReviewerResult(
            approved=False,
            issues=["prediccion de precio detectada"],
            forbidden_advice=["compra esta accion"],
        )
        assert r.approved is False
        assert len(r.issues) == 1
        assert len(r.forbidden_advice) == 1

    def test_corrected_answer(self):
        r = ReviewerResult(approved=False, corrected_answer="Respuesta revisada.")
        assert r.corrected_answer == "Respuesta revisada."


# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------


class TestConstants:
    def test_registered_tools_is_frozenset(self):
        assert isinstance(REGISTERED_TOOLS, frozenset)

    def test_registered_tools_has_ten_tools(self):
        assert len(REGISTERED_TOOLS) == 10

    def test_registered_tools_contains_expected(self):
        expected = {
            "resolve_assets",
            "get_current_price",
            "analyze_asset",
            "compare_assets",
            "render_charts",
            "get_recent_news",
            "interpret_news",
            "build_market_overview",
            "get_sec_evidence",
            "screen_assets",
        }
        assert REGISTERED_TOOLS == expected

    def test_valid_chart_types_is_frozenset(self):
        assert isinstance(VALID_CHART_TYPES, frozenset)

    def test_valid_chart_types_count(self):
        assert len(VALID_CHART_TYPES) == 11

    def test_valid_intents_contains_guardrail(self):
        assert "guardrail" in VALID_INTENTS

    def test_valid_intents_no_recommendation(self):
        assert "recommendation" not in VALID_INTENTS

    def test_valid_intents_no_price_prediction(self):
        assert "price_prediction" not in VALID_INTENTS


# ---------------------------------------------------------------------------
# Serializacion
# ---------------------------------------------------------------------------


class TestSerialization:
    def test_plan_model_dump(self):
        plan = Plan(intent="company_analysis", assets=["AAPL"], period="1y")
        d = plan.model_dump()
        assert d["intent"] == "company_analysis"
        assert d["assets"] == ["AAPL"]
        assert d["period"] == "1y"

    def test_plan_model_validate_from_dict(self):
        data = {
            "intent": "news",
            "assets": ["MSFT"],
            "requires_news": True,
        }
        plan = Plan.model_validate(data)
        assert plan.intent == "news"
        assert plan.requires_news is True

    def test_tool_call_roundtrip(self):
        tc = ToolCall(name="compare_assets", args={"tickers": ["AAPL", "MSFT"]})
        data = tc.model_dump()
        tc2 = ToolCall.model_validate(data)
        assert tc2.name == tc.name
        assert tc2.args == tc.args
