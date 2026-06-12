"""Tests de parsing flexible de periodos y tipos de grafico (Etapa 5)."""

from datetime import date

from luzia_finance.llm.intent_router import (
    DEFAULT_COMPARISON_CHARTS,
    extract_chart_types,
    extract_period,
)


class TestPeriodDirect:
    def test_direct_codes(self):
        assert extract_period("comparalo en 1m") == "1m"
        assert extract_period("dame 6m") == "6m"
        assert extract_period("en 2y por favor") == "2y"
        assert extract_period("10y") == "10y"
        assert extract_period("max") == "max"


class TestPeriodNatural:
    def test_ultimos_n_anos(self):
        assert extract_period("los ultimos 2 anos") == "2y"
        assert extract_period("ultimos 10 años") == "10y"
        assert extract_period("ultimos 5 años") == "5y"

    def test_ultimos_meses(self):
        assert extract_period("ultimos 6 meses") == "6m"
        assert extract_period("ultimos 3 meses") == "3m"

    def test_palabras(self):
        assert extract_period("durante los ultimos dos años") == "2y"
        assert extract_period("el ultimo año") == "1y"


class TestPeriodMaxSynonyms:
    def test_historicamente(self):
        assert extract_period("Tesla vs Apple historicamente") == "max"

    def test_todo_el_historico(self):
        assert extract_period("comparalos en todo el historico") == "max"

    def test_desde_siempre(self):
        assert extract_period("desde siempre") == "max"

    def test_desde_que_cotiza(self):
        assert extract_period("desde que cotiza") == "max"

    def test_todos_los_anos_disponibles(self):
        assert extract_period("todos los años disponibles") == "max"

    def test_comportamiento_historico(self):
        assert extract_period("el comportamiento historico de Apple") == "max"


class TestPeriodSinceYear:
    def test_desde_year(self):
        expected_years = date.today().year - 2020
        assert extract_period("desde 2020") == f"{expected_years}y"

    def test_desde_el_year(self):
        expected_years = date.today().year - 2018
        assert extract_period("comparalos desde el 2018") == f"{expected_years}y"


class TestPeriodNone:
    def test_no_period(self):
        assert extract_period("compara apple y microsoft") is None


class TestChartExtraction:
    def test_barras(self):
        assert "bar_metrics" in extract_chart_types("con graficos de barras")

    def test_lineas(self):
        assert "normalized_price" in extract_chart_types("muestralo en lineas")

    def test_acumulada(self):
        assert "cumulative_return" in extract_chart_types("rentabilidad acumulada")

    def test_drawdown(self):
        assert "drawdown" in extract_chart_types("solo el drawdown")

    def test_volatilidad(self):
        assert "rolling_volatility" in extract_chart_types("la volatilidad movil")

    def test_volumen(self):
        assert "volume" in extract_chart_types("y el volumen")

    def test_none_when_unspecified(self):
        assert extract_chart_types("compara apple y microsoft") == []

    def test_defaults_constant(self):
        assert DEFAULT_COMPARISON_CHARTS == [
            "normalized_price",
            "bar_metrics",
            "drawdown",
        ]
