"""Tests de contaminacion de contexto: el contexto activo no debe filtrar
tickers, nombres ni datos de una sesion anterior cuando cambia el activo.
"""

from __future__ import annotations

from luzia_finance.llm.general_chat import _has_false_availability_claim
from luzia_finance.llm.intent_router import route_intent


class TestContextDoesNotLeak:
    def test_false_availability_claim_detected(self):
        text = (
            "Basado en datos históricos hasta 2023 (mi conocimiento de entrenamiento), "
            "no tengo acceso a datos actualizados."
        )
        assert _has_false_availability_claim(text)

    def test_yahoo_redirect_detected(self):
        assert _has_false_availability_claim(
            "Para datos actuales, utiliza Yahoo Finance o Bloomberg."
        )

    def test_no_false_claim_in_correct_disclaimer(self):
        correct = (
            "Los datos mostrados proceden del último cierre disponible o de caché local "
            "y no representan necesariamente una cotización intradía en tiempo real."
        )
        assert not _has_false_availability_claim(correct)

    def test_overview_follow_up_not_routed_as_analysis(self):
        # "¿Por qué el riesgo es alto?" con contexto de overview no debe
        # enrutar a company_analysis con ticker inventado.
        intent = route_intent(
            "¿Por qué el riesgo se considera alto?", has_active_result=True
        )
        assert intent in ("active_report", "educational")

    def test_ticker_mention_only_routes_to_analysis_not_generic(self):
        intent = route_intent("NVDA", has_active_result=False)
        assert intent == "company_analysis"

    def test_oro_overview_intent(self):
        intent = route_intent("cómo va el oro?", has_active_result=False)
        assert intent == "market_overview"

    def test_overview_query_not_educational(self):
        # Una consulta de overview con ticker no debe caer en educational.
        intent = route_intent("qué pasa con Tesla?", has_active_result=False)
        assert intent != "educational"
        assert intent in ("market_overview", "company_analysis")
