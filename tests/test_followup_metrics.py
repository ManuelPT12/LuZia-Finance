"""Tests de preguntas de seguimiento de metricas con contexto de comparacion activa."""

from unittest.mock import MagicMock

from luzia_finance.agents.conversation_core import (
    ConversationContext,
    _detect_metric_type,
    is_metric_comparison_question,
    normalize_typos,
    resolve_conversation_references,
)
from luzia_finance.agents.risk_answer import summarize_metric_comparison


# ---------------------------------------------------------------------------
# normalize_typos
# ---------------------------------------------------------------------------


class TestNormalizeTypos:
    def test_volatibilidad(self):
        assert "volatilidad" in normalize_typos("volatibilidad")

    def test_rentavilidad(self):
        assert "rentabilidad" in normalize_typos("rentavilidad")

    def test_rentablidad(self):
        assert "rentabilidad" in normalize_typos("rentablidad")

    def test_drawdon(self):
        assert "drawdown" in normalize_typos("drawdon")

    def test_correct_words_unchanged(self):
        assert normalize_typos("volatilidad") == "volatilidad"
        assert normalize_typos("drawdown") == "drawdown"

    def test_no_side_effect_on_original(self):
        original = "cual tiene mas volatibilidad?"
        _ = normalize_typos(original)
        assert original == "cual tiene mas volatibilidad?"


# ---------------------------------------------------------------------------
# is_metric_comparison_question
# ---------------------------------------------------------------------------


class TestIsMetricComparisonQuestion:
    def test_volatibilidad_typo(self):
        assert is_metric_comparison_question("cual tiene mas volatibilidad?")

    def test_volatilidad_correct(self):
        assert is_metric_comparison_question("cual tiene mas volatilidad?")

    def test_rentavilidad_typo(self):
        assert is_metric_comparison_question("cual ha tenido mayor rentavilidad?")

    def test_drawdon_typo(self):
        assert is_metric_comparison_question("cual tuvo peor drawdon?")

    def test_unrelated(self):
        assert not is_metric_comparison_question("hola que tal")
        assert not is_metric_comparison_question("que es un etf")


# ---------------------------------------------------------------------------
# _detect_metric_type
# ---------------------------------------------------------------------------


class TestDetectMetricType:
    def test_volatilidad(self):
        assert _detect_metric_type("cual tiene mas volatibilidad?") == "volatility"

    def test_rentabilidad(self):
        assert _detect_metric_type("cual ha tenido mayor rentavilidad?") == "return"

    def test_drawdown(self):
        assert _detect_metric_type("cual tuvo peor drawdon?") == "drawdown"

    def test_default_is_volatility(self):
        assert _detect_metric_type("cual es mejor") == "volatility"


# ---------------------------------------------------------------------------
# resolve_conversation_references con contexto de comparacion activa
# ---------------------------------------------------------------------------


def _comp_ctx(assets=None):
    return ConversationContext(
        active_view="comparison",
        active_assets=assets or ["TSLA", "MSFT"],
        active_period="1y",
    )


class TestResolveMetricFromComparison:
    def test_volatibilidad_resuelve_metric(self):
        ref = resolve_conversation_references(
            "cual tiene mas volatibilidad?", _comp_ctx()
        )
        assert ref is not None
        assert ref.intent == "metric_from_comparison"
        assert ref.assets == ["TSLA", "MSFT"]
        assert ref.chart_types == ["volatility"]

    def test_rentavilidad_resuelve_metric(self):
        ref = resolve_conversation_references(
            "cual ha tenido mayor rentavilidad?", _comp_ctx()
        )
        assert ref is not None
        assert ref.intent == "metric_from_comparison"
        assert ref.chart_types == ["return"]

    def test_drawdon_resuelve_metric(self):
        ref = resolve_conversation_references("cual tuvo peor drawdon?", _comp_ctx())
        assert ref is not None
        assert ref.intent == "metric_from_comparison"
        assert ref.chart_types == ["drawdown"]

    def test_no_context_returns_none(self):
        ref = resolve_conversation_references(
            "cual tiene mas volatilidad?", ConversationContext()
        )
        assert ref is None

    def test_no_comparison_view_no_metric_from_comparison(self):
        ctx = ConversationContext(
            active_view="analysis", active_assets=["TSLA"], active_period="1y"
        )
        ref = resolve_conversation_references("cual tiene mas volatilidad?", ctx)
        # Con active_view != "comparison" no debe resolver como metric_from_comparison.
        assert ref is None or ref.intent != "metric_from_comparison"

    def test_does_not_trigger_on_unrelated(self):
        ref = resolve_conversation_references("hola que tal", _comp_ctx())
        assert ref is None or ref.intent != "metric_from_comparison"


# ---------------------------------------------------------------------------
# summarize_metric_comparison
# ---------------------------------------------------------------------------


def _mock_comparison(assets_data):
    result = MagicMock()
    result.requested_period = "1y"
    result.period = "1y"
    assets = []
    for ticker, name, vol, ret, dd in assets_data:
        a = MagicMock()
        a.ticker = ticker
        a.name = name
        a.annualized_volatility_pct = vol
        a.total_return_pct = ret
        a.max_drawdown_pct = dd
        assets.append(a)
    result.assets = assets
    return result


class TestSummarizeMetricComparison:
    def test_volatility_winner_mentioned(self):
        comp = _mock_comparison(
            [
                ("TSLA", "Tesla", 55.0, 30.0, -40.0),
                ("MSFT", "Microsoft", 22.0, 20.0, -15.0),
            ]
        )
        text = summarize_metric_comparison(comp, "volatility")
        assert "Tesla" in text or "TSLA" in text
        assert "55" in text
        assert "asesoramiento financiero" in text

    def test_return_winner_mentioned(self):
        comp = _mock_comparison(
            [
                ("TSLA", "Tesla", 55.0, 80.0, -40.0),
                ("MSFT", "Microsoft", 22.0, 25.0, -15.0),
            ]
        )
        text = summarize_metric_comparison(comp, "return")
        assert "Tesla" in text or "TSLA" in text
        assert "80" in text

    def test_drawdown_worst_mentioned(self):
        comp = _mock_comparison(
            [
                ("TSLA", "Tesla", 55.0, 30.0, -60.0),
                ("MSFT", "Microsoft", 22.0, 20.0, -15.0),
            ]
        )
        text = summarize_metric_comparison(comp, "drawdown")
        assert "Tesla" in text or "TSLA" in text
        assert "60" in text

    def test_disclaimer_present_all_metrics(self):
        comp = _mock_comparison(
            [("GC=F", "Oro", 15.0, 10.0, -10.0), ("CL=F", "Petroleo", 30.0, 5.0, -30.0)]
        )
        for metric in ("volatility", "return", "drawdown"):
            text = summarize_metric_comparison(comp, metric)
            assert "asesoramiento financiero" in text

    def test_not_out_of_scope(self):
        comp = _mock_comparison(
            [
                ("TSLA", "Tesla", 55.0, 30.0, -40.0),
                ("MSFT", "Microsoft", 22.0, 20.0, -15.0),
            ]
        )
        text = summarize_metric_comparison(comp, "volatility")
        assert "fuera del alcance" not in text.lower()
