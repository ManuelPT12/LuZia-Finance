"""Tests para el ConversationAgent (contexto y aclaraciones)."""

from luzia_finance.agents.conversation_agent import (
    ConversationState,
    handle_turn,
)
from luzia_finance.llm.intent_router import is_analysis_without_asset


class TestNormalFlow:
    def test_full_analysis_request(self):
        state = ConversationState()
        decision = handle_turn("Analiza Apple en 1y", state)
        assert decision.plan.intent == "company_analysis"
        assert decision.plan.assets == ["AAPL"]
        assert decision.plan.period == "1y"
        assert decision.awaiting_period_for is None

    def test_guardrail_passthrough(self):
        state = ConversationState()
        decision = handle_turn("Deberia comprar Tesla?", state)
        assert decision.plan.intent == "guardrail"
        assert decision.awaiting_period_for is None


class TestPeriodClarificationFlow:
    def test_analysis_without_period_registers_awaiting(self):
        state = ConversationState()
        decision = handle_turn("Analiza Tesla", state)
        assert decision.plan.clarification_needed is not None
        assert decision.awaiting_period_for == "TSLA"

    def test_awaiting_period_resolved_with_period(self):
        state = ConversationState(awaiting_period_for="TSLA")
        decision = handle_turn("5y", state)
        assert decision.plan.intent == "company_analysis"
        assert decision.plan.assets == ["TSLA"]
        assert decision.plan.period == "5y"
        assert decision.awaiting_period_for is None

    def test_awaiting_period_natural_language(self):
        state = ConversationState(awaiting_period_for="AAPL")
        decision = handle_turn("dame los ultimos 5 anos", state)
        assert decision.plan.period == "5y"
        assert decision.awaiting_period_for is None

    def test_awaiting_period_unresolved_keeps_state(self):
        state = ConversationState(awaiting_period_for="MSFT")
        decision = handle_turn("no se", state)
        assert decision.plan.clarification_needed is not None
        assert decision.awaiting_period_for == "MSFT"

    def test_awaiting_period_does_not_invent(self):
        state = ConversationState(awaiting_period_for="MSFT")
        decision = handle_turn("lo que sea", state)
        assert decision.plan.period is None


class TestActiveResultContext:
    def test_active_result_enables_active_report(self):
        state = ConversationState(has_active_result=True)
        decision = handle_turn("Por que el riesgo es alto?", state)
        assert decision.plan.intent == "active_report"

    def test_no_active_result_falls_through(self):
        state = ConversationState(has_active_result=False)
        decision = handle_turn("Que es la volatilidad?", state)
        assert decision.plan.intent == "educational"


def _active_comparison_state(**kw) -> ConversationState:
    base = dict(
        has_active_comparison=True,
        comparison_assets=["TSLA", "AAPL"],
        comparison_period="2y",
        comparison_chart_types=["normalized_price", "bar_metrics", "drawdown"],
    )
    base.update(kw)
    return ConversationState(**base)


class TestComparisonIncremental:
    def test_initial_comparison_full(self):
        state = ConversationState()
        decision = handle_turn(
            "Compara Tesla y Apple en 2y con graficos de barras", state
        )
        assert decision.plan.intent == "company_comparison"
        assert set(decision.plan.assets) == {"TSLA", "AAPL"}
        assert decision.plan.period == "2y"

    def test_add_asset_preserves_period_and_assets(self):
        state = _active_comparison_state()
        decision = handle_turn("Anade Nvidia", state)
        assert decision.plan.intent == "company_comparison"
        assert decision.plan.context_update is True
        assert set(decision.plan.assets) == {"TSLA", "AAPL", "NVDA"}
        assert decision.plan.period == "2y"

    def test_add_asset_runs_compare_and_render(self):
        state = _active_comparison_state()
        decision = handle_turn("Añade Nvidia", state)
        names = {t.name for t in decision.plan.tools}
        assert "compare_assets" in names
        assert "render_charts" in names

    def test_add_asset_beyond_limit_clarifies(self):
        state = _active_comparison_state(
            comparison_assets=["TSLA", "AAPL", "MSFT", "GOOGL"]
        )
        decision = handle_turn("Anade Nvidia", state)
        assert decision.plan.clarification_needed is not None

    def test_chart_only_change_runs_only_render(self):
        state = _active_comparison_state()
        decision = handle_turn("Ahora muestrame solo el drawdown", state)
        names = {t.name for t in decision.plan.tools}
        assert names == {"render_charts"}
        assert decision.plan.chart_types == ["drawdown"]
        assert set(decision.plan.assets) == {"TSLA", "AAPL"}

    def test_period_change_reruns_compare(self):
        state = _active_comparison_state()
        decision = handle_turn("Muestramelo historicamente", state)
        assert decision.plan.period == "max"
        names = {t.name for t in decision.plan.tools}
        assert "compare_assets" in names

    def test_metric_question_uses_context_no_tools(self):
        state = _active_comparison_state()
        decision = handle_turn("Cual ha tenido mayor volatilidad?", state)
        assert decision.answer_from_context_metric == "volatility"
        assert decision.plan.tools == []

    def test_metric_question_drawdown(self):
        state = _active_comparison_state()
        decision = handle_turn("Cual ha sufrido mayor drawdown?", state)
        assert decision.answer_from_context_metric == "drawdown"

    def test_fresh_comparison_not_treated_as_followup(self):
        state = _active_comparison_state()
        decision = handle_turn("Compara AMD y Nvidia en 1y", state)
        assert set(decision.plan.assets) == {"AMD", "NVDA"}
        assert decision.plan.period == "1y"


class TestComparisonPendingPeriod:
    def test_comparison_missing_period_sets_pending(self):
        state = ConversationState()
        decision = handle_turn("Compara AMD y Nvidia", state)
        assert decision.plan.clarification_needed is not None
        assert set(decision.awaiting_comparison_assets) == {"AMD", "NVDA"}

    def test_pending_period_completed_with_period(self):
        state = ConversationState(awaiting_comparison_assets=["AMD", "NVDA"])
        decision = handle_turn("2 anos", state)
        assert decision.plan.intent == "company_comparison"
        assert set(decision.plan.assets) == {"AMD", "NVDA"}
        assert decision.plan.period == "2y"
        names = {t.name for t in decision.plan.tools}
        assert "compare_assets" in names

    def test_pending_period_unresolved_keeps_pending(self):
        state = ConversationState(awaiting_comparison_assets=["AMD", "NVDA"])
        decision = handle_turn("no se", state)
        assert decision.plan.clarification_needed is not None
        assert set(decision.awaiting_comparison_assets) == {"AMD", "NVDA"}


def _overview_state(**kw) -> ConversationState:
    base = dict(
        has_active_overview=True,
        overview_ticker="NVDA",
        overview_period="1m",
    )
    base.update(kw)
    return ConversationState(**base)


class TestOverviewIncremental:
    def test_initial_overview(self):
        decision = handle_turn("Como va Nvidia?", ConversationState())
        assert decision.plan.intent == "market_overview"
        assert decision.plan.assets == ["NVDA"]
        assert decision.plan.period == "1m"

    def test_period_change_keeps_ticker(self):
        decision = handle_turn("Muestrame los ultimos 3 meses", _overview_state())
        assert decision.plan.intent == "market_overview"
        assert decision.plan.assets == ["NVDA"]
        assert decision.plan.period == "3m"
        names = {t.name for t in decision.plan.tools}
        assert "build_market_overview" in names

    def test_news_only_reuses(self):
        decision = handle_turn("Resume solo las noticias", _overview_state())
        assert decision.overview_news_only is True
        names = {t.name for t in decision.plan.tools}
        assert "get_recent_news" in names
        assert "build_market_overview" not in names

    def test_switch_to_comparison_not_overview(self):
        decision = handle_turn(
            "Ahora compara Nvidia con AMD en 2 anos", _overview_state()
        )
        assert decision.plan.intent == "company_comparison"
        assert set(decision.plan.assets) == {"NVDA", "AMD"}


class TestAnalysisWithoutAsset:
    def test_quiero_analizar_una_empresa(self):
        assert is_analysis_without_asset("quiero analizar una empresa")

    def test_quiero_estudiar_una_accion(self):
        assert is_analysis_without_asset("quiero estudiar una acción")

    def test_quiero_analizar_una_compania(self):
        assert is_analysis_without_asset("quiero analizar una compania")

    def test_analiza_tesla_has_asset(self):
        assert not is_analysis_without_asset("analiza Tesla en 1y")

    def test_quiero_analizar_tesla_has_asset(self):
        assert not is_analysis_without_asset("quiero analizar Tesla")
