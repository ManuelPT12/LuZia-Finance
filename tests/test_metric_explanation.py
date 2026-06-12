"""Tests para el modulo metric_explainer y la deteccion de peticiones de explicacion."""

from __future__ import annotations

import pytest

from luzia_finance.agents.conversation_core import is_explanation_request
from luzia_finance.agents.metric_explainer import explain_metric, metric_key_from_type


class TestIsExplanationRequest:
    def test_que_significa(self):
        assert is_explanation_request("¿Qué significa?")

    def test_que_significa_sin_acento(self):
        assert is_explanation_request("que significa")

    def test_que_quiere_decir(self):
        assert is_explanation_request("¿qué quiere decir eso?")

    def test_no_entiendo(self):
        assert is_explanation_request("no lo entiendo")

    def test_no_entiendo_variante(self):
        assert is_explanation_request("no entiendo")

    def test_explicamelo(self):
        assert is_explanation_request("explícamelo")

    def test_explicamelo_sin_acento(self):
        assert is_explanation_request("explicamelo")

    def test_eso_es_mucho(self):
        assert is_explanation_request("eso es mucho")

    def test_es_bueno_o_malo(self):
        assert is_explanation_request("es bueno o malo")

    def test_como_se_interpreta(self):
        assert is_explanation_request("¿cómo se interpreta?")

    def test_que_implica(self):
        assert is_explanation_request("¿qué implica?")

    def test_not_explanation_compara(self):
        assert not is_explanation_request("compara Tesla y Microsoft")

    def test_not_explanation_analiza(self):
        assert not is_explanation_request("analiza Apple en 1 año")

    def test_not_explanation_precio(self):
        assert not is_explanation_request("¿cuál es el precio de AAPL?")

    def test_not_explanation_volatilidad(self):
        assert not is_explanation_request("¿cuál tiene más volatilidad?")


class TestExplainMetric:
    def test_volatility_basic(self):
        result = explain_metric("volatility")
        assert "Volatilidad anualizada" in result
        assert (
            "desviación estándar" in result
            or "desviacion estandar" in result
            or "variación" in result
            or "variacion" in result
        )

    def test_volatility_contains_disclaimer(self):
        result = explain_metric("volatility")
        assert "educativa" in result.lower() or "informativa" in result.lower()

    def test_return_basic(self):
        result = explain_metric("return")
        assert "retorno" in result.lower() or "ganancia" in result.lower()

    def test_drawdown_basic(self):
        result = explain_metric("drawdown")
        assert (
            "drawdown" in result.lower()
            or "caída" in result.lower()
            or "caida" in result.lower()
        )

    def test_var_basic(self):
        result = explain_metric("var")
        assert "VaR" in result or "var" in result.lower()

    def test_correlation_basic(self):
        result = explain_metric("correlation")
        assert "correlación" in result.lower() or "correlacion" in result.lower()

    def test_risk_summary_basic(self):
        result = explain_metric("risk_summary")
        assert "riesgo" in result.lower()

    def test_unknown_key_falls_back_to_risk_summary(self):
        result = explain_metric("unknown_key")
        assert "riesgo" in result.lower()

    def test_with_comparison_values(self):
        values = [("TSLA", "Tesla", 55.3), ("MSFT", "Microsoft", 22.1)]
        result = explain_metric("volatility", comparison_values=values)
        assert "Tesla" in result
        assert "Microsoft" in result
        assert "55.30" in result
        assert "22.10" in result

    def test_with_comparison_values_includes_context_phrase(self):
        values = [("TSLA", "Tesla", 55.3)]
        result = explain_metric("volatility", comparison_values=values)
        assert "comparación" in result.lower() or "comparacion" in result.lower()

    def test_no_comparison_values_omits_table(self):
        result = explain_metric("volatility")
        assert "Tesla" not in result
        assert "TSLA" not in result


class TestMetricKeyFromType:
    @pytest.mark.parametrize(
        "metric_type,expected",
        [
            ("volatility", "volatility"),
            ("return", "return"),
            ("drawdown", "drawdown"),
            ("var", "var"),
            ("correlation", "correlation"),
            ("risk_summary", "risk_summary"),
            ("annualized_return", "annualized_return"),
        ],
    )
    def test_known_types(self, metric_type, expected):
        assert metric_key_from_type(metric_type) == expected

    def test_unknown_type_falls_back(self):
        assert metric_key_from_type("xyz_unknown") == "risk_summary"
