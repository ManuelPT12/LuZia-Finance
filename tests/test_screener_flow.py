"""Tests del planner/router y del flujo del screener (Etapa 7)."""

from luzia_finance.agents.schemas import ToolResult
from luzia_finance.agents.planner_agent import build_plan
from luzia_finance.screener.schema import ScreenerEntry, ScreenerResult
from luzia_finance.ui import screener_flow
from luzia_finance.ui.screener_flow import process_screener_turn


def _result(tickers=("AAA", "BBB", "CCC"), criterion="historical_return"):
    entries = [
        ScreenerEntry(
            rank=i + 1,
            ticker=t,
            name=f"{t} Inc.",
            sector="Technology",
            total_return_pct=10.0 - i,
            annualized_return_pct=8.0 - i,
            annualized_volatility_pct=20.0 + i,
            var_95_pct=-2.0 - i,
            max_drawdown_pct=-5.0 - i,
            average_volume=1_000_000,
            risk_adjusted_return=0.4,
            balanced_score=0.5,
            data_source="yfinance",
            data_available=True,
        )
        for i, t in enumerate(tickers)
    ]
    return ScreenerResult(
        universe_id="technology_demo",
        universe_name="Tecnologicas seleccionadas",
        universe_description="d",
        universe_updated_at="2026-01-01",
        universe_limitation="lim",
        requested_period="2y",
        criterion=criterion,
        top_n=len(tickers),
        entries=entries,
        excluded=[],
        generated_at="x",
        data_date="",
        limitations=["No constituye una recomendacion de inversion."],
    )


# ---------------------------------------------------------------------------
# Planner / router
# ---------------------------------------------------------------------------


class TestPlanner:
    def test_tech_top5_return_2y(self):
        plan = build_plan(
            "Muestrame las cinco tecnologicas con mayor rentabilidad historica en dos anos"
        )
        assert plan.intent == "screener"
        assert plan.universe == "technology_demo"
        assert plan.criterion == "historical_return"
        assert plan.top_n == 5
        assert plan.period == "2y"

    def test_lowest_volatility_1y(self):
        plan = build_plan("Empresas tecnologicas con menor volatilidad")
        assert plan.intent == "screener"
        assert plan.criterion == "lowest_volatility"
        assert plan.period == "1y"

    def test_ibex_sample(self):
        plan = build_plan("Quiero explorar activos del IBEX con menor drawdown")
        assert plan.intent == "screener"
        assert plan.universe == "ibex35_sample"
        assert plan.criterion == "lowest_drawdown"

    def test_missing_universe_clarifies(self):
        plan = build_plan("Dame cinco empresas para investigar")
        assert plan.intent == "screener"
        assert plan.clarification_needed is not None

    def test_missing_criterion_clarifies(self):
        plan = build_plan("Ranking historico del IBEX")
        assert plan.intent == "screener"
        assert plan.universe == "ibex35_sample"
        assert plan.criterion is None
        assert plan.clarification_needed is not None

    def test_investment_request_is_guardrail(self):
        plan = build_plan("Tengo 1000 euros, donde invertirias?")
        assert plan.intent == "guardrail"


# ---------------------------------------------------------------------------
# Flujo
# ---------------------------------------------------------------------------


def _ctx(**kw):
    base = dict(
        has_active_result=False,
        has_active_comparison=False,
        has_active_overview=False,
        active_screener_result=None,
        universe=None,
        criterion=None,
        period=None,
        top_n=5,
    )
    base.update(kw)
    return base


class TestFlow:
    def test_non_screener_returns_none(self):
        assert process_screener_turn("Que es el VaR?", **_ctx()) is None

    def test_investment_offer(self):
        t = process_screener_turn("Tengo 1000 euros, donde invertirias?", **_ctx())
        assert t is not None
        assert t.response_type == "rejection"
        assert "screener educativo" in t.response.lower()

    def test_execute_screener(self, monkeypatch):
        produced = _result()
        monkeypatch.setattr(
            screener_flow,
            "execute_plan",
            lambda plan, on_progress=None: [
                ToolResult(tool_name="screen_assets", success=True, data=produced)
            ],
        )
        t = process_screener_turn(
            "Muestrame cinco tecnologicas con mayor rentabilidad historica en 2 anos",
            **_ctx(),
        )
        assert t is not None
        assert t.ran_tools is True
        assert t.screener_result is produced
        assert t.universe == "technology_demo"

    def test_incremental_change_criterion(self, monkeypatch):
        produced = _result(criterion="lowest_volatility")
        captured = {}

        def _fake(plan, on_progress=None):
            captured["criterion"] = plan.criterion
            captured["universe"] = plan.universe
            return [ToolResult(tool_name="screen_assets", success=True, data=produced)]

        monkeypatch.setattr(screener_flow, "execute_plan", _fake)
        t = process_screener_turn(
            "Ahora ordenalas por menor volatilidad",
            **_ctx(
                active_screener_result=_result(),
                universe="technology_demo",
                criterion="historical_return",
                period="2y",
                top_n=5,
            ),
        )
        assert t is not None
        assert captured["criterion"] == "lowest_volatility"
        assert captured["universe"] == "technology_demo"

    def test_incremental_change_top_n(self, monkeypatch):
        captured = {}

        def _fake(plan, on_progress=None):
            captured["top_n"] = plan.top_n
            return [ToolResult(tool_name="screen_assets", success=True, data=_result())]

        monkeypatch.setattr(screener_flow, "execute_plan", _fake)
        process_screener_turn(
            "Muestrame solo tres",
            **_ctx(
                active_screener_result=_result(),
                universe="technology_demo",
                criterion="historical_return",
                period="2y",
                top_n=5,
            ),
        )
        assert captured["top_n"] == 3

    def test_compare_first_two_switches(self):
        t = process_screener_turn(
            "Compara las dos primeras",
            **_ctx(
                active_screener_result=_result(),
                universe="technology_demo",
                criterion="historical_return",
                period="2y",
                top_n=3,
            ),
        )
        assert t is not None
        assert t.switch_to_comparison is True
        assert t.compare_tickers == ["AAA", "BBB"]

    def test_buy_question_after_screener(self):
        # "Cual comprarias tu?" -> rechazo con oferta de comparar (no recomienda).
        t = process_screener_turn(
            "Cual comprarias tu?",
            **_ctx(
                active_screener_result=_result(),
                universe="technology_demo",
                criterion="historical_return",
                period="2y",
                top_n=3,
            ),
        )
        assert t is not None
        assert t.response_type == "rejection"
        assert "no puedo recomendar" in t.response.lower()
