"""Tests de la politica de respuesta minima: no usar full_analysis salvo analisis."""

from luzia_finance.agents.conversation_core import (
    ConversationContext,
    resolve_conversation_references,
)
from luzia_finance.agents.planner_agent import build_plan
from luzia_finance.agents.schemas import ResponseScope


class TestNoDefaultFullAnalysis:
    def test_overview_not_full(self):
        assert (
            build_plan("Como va Tesla?").response_scope != ResponseScope.full_analysis
        )

    def test_news_not_full(self):
        assert (
            build_plan("Noticias de Tesla").response_scope
            != ResponseScope.full_analysis
        )

    def test_price_not_full(self):
        assert (
            build_plan("A cuanto cotiza Tesla?").response_scope
            != ResponseScope.full_analysis
        )

    def test_comparison_not_full(self):
        assert (
            build_plan("Compara Apple y Tesla en 1y").response_scope
            != ResponseScope.full_analysis
        )


class TestReferenceScopes:
    def _ctx(self, assets, view="comparison"):
        return ConversationContext(
            active_view=view, active_assets=assets, active_period="1y"
        )

    def test_risk_followup_is_risks_only(self):
        ref = resolve_conversation_references(
            "¿Qué riesgos tiene Tesla?", self._ctx(["TSLA"], view="analysis")
        )
        assert ref.response_scope == ResponseScope.risks_only

    def test_compare_risks_is_risks_only(self):
        ref = resolve_conversation_references(
            "riesgos de ambas", self._ctx(["TSLA", "MSFT"])
        )
        assert ref.response_scope == ResponseScope.risks_only

    def test_chart_followup_is_chart_only(self):
        ref = resolve_conversation_references(
            "enséñame solo el drawdown", self._ctx(["TSLA"], view="analysis")
        )
        assert ref.response_scope == ResponseScope.chart_only

    def test_pronoun_comparison_is_summary(self):
        ref = resolve_conversation_references(
            "compáralo con Microsoft", self._ctx(["TSLA"], view="analysis")
        )
        assert ref.response_scope == ResponseScope.comparison_summary
