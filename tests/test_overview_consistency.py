"""Tests de consistencia del overview: el ticker activo no debe contaminarse
con resultados de analisis anteriores de otros activos.
"""

from __future__ import annotations

from luzia_finance.llm.intent_router import extract_ticker, route_intent


class TestOverviewTickerConsistency:
    def test_overview_oro_extracts_gold_ticker(self):
        # "overview oro" debe extraer el ticker de oro, no AAPL ni otro.
        ticker = extract_ticker("cómo va el oro hoy")
        # GLD o XAU o similar — solo verificamos que no sea AAPL ni TSLA
        assert ticker is not None
        assert ticker not in ("AAPL", "TSLA", "MSFT", "NVDA")

    def test_overview_oro_routes_to_market_overview(self):
        assert route_intent("cómo va el oro") == "market_overview"

    def test_overview_nvda_routes_to_market_overview(self):
        assert route_intent("cómo va Nvidia?") == "market_overview"

    def test_analysis_followup_with_active_result(self):
        # Pregunta de seguimiento sobre informe activo debe usar active_report, no educational.
        assert (
            route_intent("por qué el riesgo es alto?", has_active_result=True)
            == "active_report"
        )

    def test_analysis_followup_without_active_result(self):
        # Sin resultado activo, la misma pregunta puede ser educational.
        intent = route_intent("por qué el riesgo es alto?", has_active_result=False)
        assert intent in ("educational", "out_of_scope")


class TestScreenerFollowupRouting:
    def test_cinco_tecnologicas_routes_to_screener(self):
        msg = "Muéstrame las cinco tecnológicas con mayor rentabilidad en dos años."
        assert route_intent(msg) == "screener"

    def test_tecnologicas_with_criterion_routes_to_screener(self):
        assert (
            route_intent("tecnológicas con mayor rentabilidad histórica") == "screener"
        )

    def test_materias_primas_con_criteria_screener(self):
        assert route_intent("materias primas con menor volatilidad") == "screener"
