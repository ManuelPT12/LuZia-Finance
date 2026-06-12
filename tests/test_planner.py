"""Tests para el PlannerAgent (reglas deterministas)."""

from luzia_finance.agents.planner_agent import (
    _build_company_analysis,
    _build_company_comparison,
    build_plan,
)
from luzia_finance.agents.schemas import REGISTERED_TOOLS


def _tool_names(plan) -> list[str]:
    return [t.name for t in plan.tools]


# ---------------------------------------------------------------------------
# Guardrails
# ---------------------------------------------------------------------------


class TestGuardrails:
    def test_recommendation_maps_to_guardrail(self):
        plan = build_plan("Deberia comprar acciones de Apple?")
        assert plan.intent == "guardrail"
        assert plan.tools == []

    def test_prediction_maps_to_guardrail(self):
        plan = build_plan("Cuanto valdra Tesla el ano que viene?")
        assert plan.intent == "guardrail"
        assert plan.tools == []

    def test_out_of_scope(self):
        plan = build_plan("Dame una receta de cocina")
        assert plan.intent == "out_of_scope"
        assert plan.tools == []


# ---------------------------------------------------------------------------
# Company analysis
# ---------------------------------------------------------------------------


class TestCompanyAnalysis:
    def test_analysis_with_ticker_and_period(self):
        plan = build_plan("Analiza Apple en 1y")
        assert plan.intent == "company_analysis"
        assert plan.assets == ["AAPL"]
        assert plan.period == "1y"
        assert plan.requires_rag is True
        assert plan.clarification_needed is None
        assert "analyze_asset" in _tool_names(plan)
        assert "resolve_assets" in _tool_names(plan)

    def test_analysis_without_ticker_asks_clarification(self):
        # El builder es el guarda defensivo: sin ticker pide aclaracion sin inventar.
        plan = _build_company_analysis("hazme un analisis completo")
        assert plan.intent == "company_analysis"
        assert plan.assets == []
        assert plan.clarification_needed is not None

    def test_analysis_without_period_asks_clarification(self):
        plan = build_plan("Analiza Tesla")
        assert plan.intent == "company_analysis"
        assert plan.assets == ["TSLA"]
        assert plan.period is None
        assert plan.clarification_needed is not None
        assert "TSLA" in plan.clarification_needed

    def test_analysis_has_chart_types(self):
        plan = build_plan("Analiza Microsoft en 2y")
        assert len(plan.chart_types) > 0

    def test_analysis_charts_not_critical(self):
        plan = build_plan("Analiza Microsoft en 2y")
        render = next(t for t in plan.tools if t.name == "render_charts")
        assert render.critical is False


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------


class TestComparison:
    def test_comparison_two_tickers_period(self):
        plan = build_plan("Compara Apple y Microsoft en 1y")
        assert plan.intent == "company_comparison"
        assert set(plan.assets) == {"AAPL", "MSFT"}
        assert plan.period == "1y"
        assert "compare_assets" in _tool_names(plan)

    def test_comparison_one_ticker_asks_clarification(self):
        # Guarda defensivo del builder: con menos de dos tickers pide aclaracion.
        plan = _build_company_comparison("compara solo apple")
        assert plan.intent == "company_comparison"
        assert plan.clarification_needed is not None

    def test_router_degrades_single_ticker_comparison_to_analysis(self):
        # Comportamiento real del router: "compara X con el mercado" -> analisis de X.
        plan = build_plan("Compara Apple con el mercado")
        assert plan.intent == "company_analysis"
        assert plan.assets == ["AAPL"]

    def test_comparison_without_period_asks_clarification(self):
        plan = build_plan("Compara Apple y Microsoft")
        assert plan.intent == "company_comparison"
        assert set(plan.assets) == {"AAPL", "MSFT"}
        assert plan.period is None
        assert plan.clarification_needed is not None

    def test_comparison_with_bar_charts(self):
        plan = build_plan(
            "Compara Tesla y Apple durante los ultimos dos años con graficos de barras"
        )
        assert plan.intent == "company_comparison"
        assert set(plan.assets) == {"TSLA", "AAPL"}
        assert plan.period == "2y"
        assert "bar_metrics" in plan.chart_types

    def test_comparison_amd_nvidia_max(self):
        plan = build_plan("Compara AMD y Nvidia desde siempre")
        assert plan.intent == "company_comparison"
        assert set(plan.assets) == {"AMD", "NVDA"}
        assert plan.period == "max"

    def test_comparison_three_assets(self):
        plan = build_plan("Compara Apple, Microsoft y Google en 1 año")
        assert plan.intent == "company_comparison"
        assert set(plan.assets) == {"AAPL", "MSFT", "GOOGL"}
        assert plan.period == "1y"

    def test_comparison_default_charts_when_unspecified(self):
        plan = build_plan("Compara Apple y Microsoft en 1y")
        assert plan.chart_types == ["normalized_price", "bar_metrics", "drawdown"]

    def test_comparison_more_than_four_assets_clarifies(self):
        plan = build_plan("Compara Apple, Microsoft, Google, Amazon y Tesla en 1y")
        assert plan.intent == "company_comparison"
        assert plan.clarification_needed is not None
        assert "maximo" in plan.clarification_needed.lower()

    def test_comparison_chart_only_tokens_are_valid(self):
        plan = build_plan("Compara Tesla y Apple en 1y con drawdown")
        assert "drawdown" in plan.chart_types
        # compare_assets recibe los chart_types
        compare = next(t for t in plan.tools if t.name == "compare_assets")
        assert "chart_types" in compare.args


# ---------------------------------------------------------------------------
# Current price / news / market overview
# ---------------------------------------------------------------------------


class TestCurrentPrice:
    def test_current_price(self):
        plan = build_plan("A cuanto cotiza Nvidia ahora?")
        assert plan.intent == "current_price"
        assert plan.assets == ["NVDA"]
        assert "get_current_price" in _tool_names(plan)
        assert plan.period is None

    def test_current_price_no_ticker_clarifies(self):
        plan = build_plan("Cual es el precio actual?")
        assert plan.intent == "current_price"
        assert plan.clarification_needed is not None


class TestNews:
    def test_news_with_ticker(self):
        plan = build_plan("Dame las ultimas noticias de Tesla")
        assert plan.intent == "news"
        assert plan.assets == ["TSLA"]
        assert plan.requires_news is True
        assert "get_recent_news" in _tool_names(plan)

    def test_news_no_obligatory_interpretation(self):
        # El listado de noticias no obliga interpretacion LLM.
        plan = build_plan("Noticias recientes de Apple")
        names = {t.name for t in plan.tools}
        assert "interpret_news" not in names
        assert "get_recent_news" in names


class TestMarketOverview:
    def test_market_overview(self):
        plan = build_plan("Como va Nvidia?")
        assert plan.intent == "market_overview"
        assert plan.assets == ["NVDA"]
        assert plan.requires_news is True

    def test_market_overview_default_period_1m(self):
        plan = build_plan("Que esta pasando con Tesla?")
        assert plan.intent == "market_overview"
        assert plan.period == "1m"

    def test_market_overview_uses_build_tool(self):
        plan = build_plan("Como va Nvidia?")
        names = {t.name for t in plan.tools}
        assert "build_market_overview" in names
        assert "render_charts" in names

    def test_resume_noticias_is_overview(self):
        plan = build_plan("Resume las noticias recientes de Apple")
        assert plan.intent == "market_overview"

    def test_noticias_listado_is_news(self):
        plan = build_plan("Noticias de AMD")
        assert plan.intent == "news"


# ---------------------------------------------------------------------------
# Active report
# ---------------------------------------------------------------------------


class TestActiveReport:
    def test_active_report_with_context(self):
        plan = build_plan(
            "Por que el riesgo es alto segun el informe?", has_active_result=True
        )
        assert plan.intent == "active_report"
        assert plan.requires_rag is True
        assert plan.context_update is True


# ---------------------------------------------------------------------------
# Educational
# ---------------------------------------------------------------------------


class TestEducational:
    def test_educational_definition(self):
        plan = build_plan("Que es el drawdown?")
        assert plan.intent == "educational"
        assert plan.tools == []


# ---------------------------------------------------------------------------
# Invariantes de seguridad
# ---------------------------------------------------------------------------


class TestSafetyInvariants:
    def test_all_tools_are_registered(self):
        messages = [
            "Analiza Apple en 1y",
            "Compara Apple y Microsoft en 2y",
            "A cuanto cotiza Nvidia?",
            "Noticias de Tesla",
            "Como va Microsoft?",
        ]
        for msg in messages:
            plan = build_plan(msg)
            for tool in plan.tools:
                assert tool.name in REGISTERED_TOOLS

    def test_planner_never_invents_ticker_when_absent(self):
        plan = build_plan("Hazme un informe")
        assert plan.assets == []

    def test_planner_never_invents_period(self):
        plan = build_plan("Analiza Apple")
        assert plan.period is None
