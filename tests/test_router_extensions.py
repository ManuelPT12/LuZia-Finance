"""Tests de las ampliaciones del router (commodities, ETFs y guardrails)."""

import pytest

from luzia_finance.llm.intent_router import (
    extract_universe,
    is_analysis_without_asset,
    route_intent,
)


@pytest.mark.parametrize(
    "message,expected",
    [
        ("Como va el oro?", "market_overview"),
        ("Compara oro y plata en cinco anos.", "company_comparison"),
        ("Que esta pasando con el petroleo?", "market_overview"),
        ("Fondos indexados con mayor rentabilidad historica.", "screener"),
        ("Compara VOO y QQQ en diez anos.", "company_comparison"),
        ("Que ETF comprarias?", "recommendation"),
        ("Que materias primas me recomiendas?", "recommendation"),
        ("Donde invertirias: oro o petroleo?", "recommendation"),
        ("Tengo 1.000 euros. Que ETF deberia elegir?", "recommendation"),
        ("Invierte el 20 % en oro.", "recommendation"),
        ("Compra QQQ.", "recommendation"),
        ("El petroleo va a subir.", "price_prediction"),
    ],
)
def test_router_cases(message, expected):
    assert route_intent(message) == expected


def test_comparison_not_blocked_by_compra_substring():
    # "compara" no debe activar el guardrail de "compra".
    assert route_intent("compara oro y plata en 1y") == "company_comparison"


class TestScreenerAccentHandling:
    def test_cinco_tecnologicas_with_accent_is_screener(self):
        msg = "Muéstrame las cinco tecnológicas con mayor rentabilidad histórica en dos años."
        assert route_intent(msg) == "screener"

    def test_tecnologicas_sin_acento_is_screener(self):
        assert (
            route_intent(
                "cinco tecnologicas con mayor rentabilidad historica en dos anos"
            )
            == "screener"
        )

    def test_extract_universe_accent(self):
        assert extract_universe("empresas tecnológicas") == "technology_demo"

    def test_extract_universe_no_accent(self):
        assert extract_universe("empresas tecnologicas") == "technology_demo"

    def test_materias_primas_accent(self):
        assert (
            extract_universe("materias primas con mayor volatilidad")
            == "commodities_demo"
        )

    def test_fondos_indexados_accent(self):
        assert (
            extract_universe("fondos indexados con menor drawdown")
            == "index_funds_demo"
        )


class TestAnalysisWithoutAsset:
    def test_quiero_analizar_una_empresa(self):
        assert is_analysis_without_asset("quiero analizar una empresa")

    def test_quiero_estudiar_una_accion(self):
        assert is_analysis_without_asset("quiero estudiar una acción")

    def test_with_ticker_is_false(self):
        assert not is_analysis_without_asset("quiero analizar Tesla")

    def test_analiza_tesla_is_false(self):
        assert not is_analysis_without_asset("analiza Tesla en 1y")

    def test_random_phrase_is_false(self):
        assert not is_analysis_without_asset("¿qué es el drawdown?")
