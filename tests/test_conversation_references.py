"""Tests de la resolucion determinista de referencias conversacionales."""

from luzia_finance.agents.conversation_core import (
    ConversationContext,
    resolve_conversation_references,
    resolve_referenced_assets,
)


def _ctx(assets, view="comparison", period="1y"):
    return ConversationContext(
        active_view=view, active_assets=assets, active_period=period
    )


class TestReferencedAssets:
    def test_lo_singular(self):
        assert resolve_referenced_assets("compáralo con Apple", ["TSLA"]) == ["TSLA"]

    def test_ambas(self):
        assert resolve_referenced_assets("riesgos de ambas", ["TSLA", "MSFT"]) == [
            "TSLA",
            "MSFT",
        ]

    def test_las_dos(self):
        assert resolve_referenced_assets("las dos", ["TSLA", "MSFT"]) == [
            "TSLA",
            "MSFT",
        ]

    def test_la_primera(self):
        assert resolve_referenced_assets("la primera", ["TSLA", "MSFT"]) == ["TSLA"]

    def test_la_segunda(self):
        assert resolve_referenced_assets("la segunda", ["TSLA", "MSFT"]) == ["MSFT"]

    def test_no_reference_returns_empty(self):
        assert resolve_referenced_assets("compara Apple y Google", ["TSLA"]) == []


class TestResolveReferences:
    def test_compáralo_pronoun_comparison(self):
        ref = resolve_conversation_references(
            "Compáralo con Microsoft.", _ctx(["TSLA"], view="analysis")
        )
        assert ref is not None
        assert ref.intent == "company_comparison"
        assert ref.assets == ["TSLA", "MSFT"]
        assert ref.period == "1y"

    def test_riesgos_de_ambas(self):
        ref = resolve_conversation_references(
            "Dime los riesgos de ambas.", _ctx(["TSLA", "MSFT"])
        )
        assert ref is not None
        assert ref.intent == "compare_risks"
        assert ref.assets == ["TSLA", "MSFT"]

    def test_quita_y_anade(self):
        ref = resolve_conversation_references(
            "Quita Tesla y añade Apple.", _ctx(["TSLA", "MSFT", "NVDA"])
        )
        assert ref is not None
        assert ref.intent == "company_comparison"
        assert ref.assets == ["MSFT", "NVDA", "AAPL"]

    def test_anade_activo(self):
        ref = resolve_conversation_references("Añade Nvidia.", _ctx(["TSLA", "MSFT"]))
        assert ref is not None
        assert ref.assets == ["TSLA", "MSFT", "NVDA"]

    def test_risk_single_from_context(self):
        ref = resolve_conversation_references(
            "¿Qué riesgos tiene Tesla?", _ctx(["TSLA"], view="analysis")
        )
        assert ref is not None
        assert ref.intent == "risk_question"
        assert ref.assets == ["TSLA"]

    def test_chart_followup_single_asset(self):
        ref = resolve_conversation_references(
            "Enséñame solo el drawdown.", _ctx(["TSLA"], view="analysis")
        )
        assert ref is not None
        assert ref.intent == "chart_request"
        assert "drawdown" in ref.chart_types

    def test_no_context_returns_none(self):
        assert resolve_conversation_references("Compáralo con Apple", _ctx([])) is None
