"""Tests de la separacion intencion / profundidad de respuesta (ResponseScope)."""

from luzia_finance.agents.conversation_core import detect_response_scope
from luzia_finance.agents.planner_agent import build_plan
from luzia_finance.agents.schemas import ResponseScope


class TestDetectScope:
    def test_chart_request_is_chart_only(self):
        assert (
            detect_response_scope("una gráfica de barras de Tesla")
            == ResponseScope.chart_only
        )

    def test_risk_question_is_risks_only(self):
        assert (
            detect_response_scope("¿Qué riesgos tiene Tesla?")
            == ResponseScope.risks_only
        )

    def test_overview_is_compact(self):
        assert (
            detect_response_scope("¿Cómo va Nvidia?") == ResponseScope.overview_compact
        )

    def test_comparison_is_summary(self):
        assert (
            detect_response_scope("compara Apple con Microsoft")
            == ResponseScope.comparison_summary
        )

    def test_full_report_explicit(self):
        assert (
            detect_response_scope("genera un informe completo de Tesla")
            == ResponseScope.full_report
        )

    def test_full_analysis_explicit(self):
        assert (
            detect_response_scope("analiza Tesla en profundidad")
            == ResponseScope.full_analysis
        )


class TestPlanScope:
    def test_analysis_default_is_full_analysis_not_report(self):
        plan = build_plan("Analiza Apple en 1y")
        assert plan.response_scope == ResponseScope.full_analysis

    def test_informe_completo_is_full_report(self):
        plan = build_plan("Genera un informe completo de Apple en 1y")
        assert plan.response_scope == ResponseScope.full_report

    def test_overview_scope_compact(self):
        plan = build_plan("Como va Nvidia?")
        assert plan.response_scope == ResponseScope.overview_compact

    def test_comparison_scope_summary(self):
        plan = build_plan("Compara Apple y Microsoft en 1y")
        assert plan.response_scope == ResponseScope.comparison_summary

    def test_news_scope_news_only(self):
        plan = build_plan("Noticias de Tesla")
        assert plan.response_scope == ResponseScope.news_only

    def test_educational_scope_answer_only(self):
        plan = build_plan("Que es el drawdown?")
        assert plan.response_scope == ResponseScope.answer_only

    def test_no_scope_defaults_to_full_analysis_only_for_analysis(self):
        # Ninguna otra intencion debe quedar en full_analysis por defecto.
        for msg in ("Que es el VaR?", "Como va Apple?", "Noticias de Apple"):
            assert build_plan(msg).response_scope != ResponseScope.full_analysis
