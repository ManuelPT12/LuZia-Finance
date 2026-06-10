"""Tests para el flujo de analisis automatico desde el chat y la correccion de truncamiento."""

import pytest

from luzia_finance.llm.intent_router import extract_period, extract_ticker, route_intent
from luzia_finance.llm.text_utils import ensure_complete_sentence


# ---------------------------------------------------------------------------
# Deteccion combinada ticker + periodo (base del auto-launch)
# ---------------------------------------------------------------------------


class TestAutoAnalysisDetection:
    @pytest.mark.parametrize(
        "msg, expected_ticker, expected_period",
        [
            ("Analiza Tesla en 1 ano", "TSLA", "1y"),
            ("analiza apple en 6 meses", "AAPL", "6m"),
            ("Quiero analizar Microsoft en 3 meses", "MSFT", "3m"),
            ("analiza nvidia en dos anos", "NVDA", "2y"),
            ("dame el analisis de amazon a 1 mes", "AMZN", "1m"),
            ("analiza meta en 5 anos", "META", "5y"),
        ],
    )
    def test_ticker_and_period_detected_together(
        self, msg, expected_ticker, expected_period
    ):
        assert extract_ticker(msg) == expected_ticker
        assert extract_period(msg) == expected_period

    @pytest.mark.parametrize(
        "msg, expected_ticker",
        [
            ("Analiza Tesla", "TSLA"),
            ("quiero ver Apple", "AAPL"),
            ("dame info de Google", "GOOGL"),
        ],
    )
    def test_ticker_detected_without_period(self, msg, expected_ticker):
        assert extract_ticker(msg) == expected_ticker
        assert extract_period(msg) is None

    @pytest.mark.parametrize(
        "msg, expected_period",
        [
            ("1y", "1y"),
            ("6m", "6m"),
            ("3y", "3y"),
            ("1 ano", "1y"),
            ("seis meses", "6m"),
            ("tres meses", "3m"),
            ("dos anos", "2y"),
            ("tres anos", "3y"),
            ("tres años", "3y"),
            ("cinco anos", "5y"),
            ("un mes", "1m"),
        ],
    )
    def test_period_detected_from_followup_message(self, msg, expected_period):
        """Simula al usuario respondiendo solo el periodo tras ser preguntado."""
        assert extract_period(msg) == expected_period
        assert extract_ticker(msg) is None

    def test_seis_meses_not_matched_as_mes(self):
        """Regresion: 'seis meses' no debe resolverse como 1m (bug anterior)."""
        assert extract_period("seis meses") == "6m"
        assert extract_period("Analiza Tesla en seis meses") == "6m"

    @pytest.mark.parametrize(
        "msg",
        [
            "analiza amd en 3 anos",
            "analiza amd en 3 años",
            "analiza AMD en tres anos",
            "analiza AMD en tres años",
            "hazme un informe de amd en 3 anos",
        ],
    )
    def test_tres_anos_detected_as_3y(self, msg):
        """Regresion: '3 anos'/'3 anos' no debe resolverse como 1y."""
        assert extract_period(msg) == "3y"

    def test_3y_token_detected(self):
        assert extract_period("3y") == "3y"
        assert extract_period("Analiza Tesla en 3y") == "3y"

    def test_amd_tres_anos_full_flow(self):
        """El mensaje completo detecta AMD y 3y correctamente."""
        msg = "analiza amd en 3 anos"
        assert extract_ticker(msg) == "AMD"
        assert extract_period(msg) == "3y"


# ---------------------------------------------------------------------------
# Periodos dinamicos — cualquier numero de anos/meses + historico
# ---------------------------------------------------------------------------


class TestDynamicPeriods:
    @pytest.mark.parametrize(
        "msg, expected",
        [
            ("analiza tesla en 4 anos", "4y"),
            ("analiza tesla en 4 años", "4y"),
            ("analiza apple en 9 anos", "9y"),
            ("analiza microsoft en 25 anos", "25y"),
            ("analiza nvidia en 7 anos", "7y"),
            ("analiza ibm en 4 meses", "4m"),
            ("analiza tesla en 8 meses", "8m"),
            ("analiza apple en 18 meses", "18m"),
        ],
    )
    def test_arbitrary_numeric_period(self, msg, expected):
        assert extract_period(msg) == expected

    @pytest.mark.parametrize(
        "msg",
        [
            "analiza tesla con el historico completo",
            "analiza apple en historico",
            "dame el historico de tesla",
            "quiero el historico historico de microsoft",
            "analiza con todo el historico disponible",
        ],
    )
    def test_historico_returns_max(self, msg):
        assert extract_period(msg) == "max"

    def test_max_token_direct(self):
        assert extract_period("max") == "max"
        assert extract_period("analiza tesla en max") == "max"

    def test_period_not_detected_when_no_period_mention(self):
        assert extract_period("analiza tesla") is None
        assert extract_period("que es el VaR") is None

    def test_historico_with_explicit_years_uses_years(self):
        """Si el mensaje tiene 'historico' pero tambien '2 anos', usa 2y no max."""
        assert extract_period("dame el historico de 2 anos de tesla") == "2y"


# ---------------------------------------------------------------------------
# Intent de analisis
# ---------------------------------------------------------------------------


class TestCompanyAnalysisIntent:
    @pytest.mark.parametrize(
        "msg",
        [
            "Analiza Tesla en 1 ano",
            "analiza Apple en 6 meses",
            "dame el analisis de Microsoft",
            "quiero analizar TSLA",
            "analisis de amazon a 1y",
        ],
    )
    def test_routes_to_company_analysis(self, msg):
        assert route_intent(msg, has_active_result=False) == "company_analysis"

    def test_no_active_result_does_not_affect_detection(self):
        intent_with = route_intent("Analiza Tesla en 1y", has_active_result=True)
        intent_without = route_intent("Analiza Tesla en 1y", has_active_result=False)
        assert intent_with == intent_without == "company_analysis"


# ---------------------------------------------------------------------------
# Guardrails siguen activos cuando hay analisis activo
# ---------------------------------------------------------------------------


class TestGuardrailsWithActiveResult:
    def test_recommendation_rejected_with_active(self):
        assert (
            route_intent("Deberia comprar Tesla?", has_active_result=True)
            == "recommendation"
        )

    def test_prediction_rejected_with_active(self):
        assert (
            route_intent("Cuanto valdra en 3 meses?", has_active_result=True)
            == "price_prediction"
        )

    def test_out_of_scope_rejected_with_active(self):
        # El router usa palabras clave especificas; "futbol" y "cocina" estan en la lista
        assert (
            route_intent("Que tal el futbol hoy?", has_active_result=True)
            == "out_of_scope"
        )
        assert (
            route_intent("Dame una receta de cocina", has_active_result=True)
            == "out_of_scope"
        )

    def test_educational_allowed_with_active(self):
        intent = route_intent("Que es el drawdown?", has_active_result=True)
        assert intent == "educational"


# ---------------------------------------------------------------------------
# ensure_complete_sentence — correccion de truncamiento
# ---------------------------------------------------------------------------


class TestEnsureCompleteSentence:
    def test_already_complete_unchanged(self):
        text = "La volatilidad es alta. El riesgo es elevado."
        assert ensure_complete_sentence(text) == text

    def test_truncated_mid_word_is_trimmed(self):
        text = "La empresa fue fundada en 2003. Reporto ingresos de 97 millones y un beneficio neto de"
        result = ensure_complete_sentence(text)
        assert result.endswith(".")
        assert "2003." in result

    def test_truncated_in_middle_of_sentence(self):
        text = "En 2023, Tesla reporto ingresos de 97.690 millones. En 2024, la empresa"
        result = ensure_complete_sentence(text)
        assert result.endswith(".")
        assert "2023" in result

    def test_ends_with_question_mark_unchanged(self):
        text = "Que es el VaR?"
        assert ensure_complete_sentence(text) == text

    def test_ends_with_exclamation_unchanged(self):
        text = "El riesgo es muy elevado!"
        assert ensure_complete_sentence(text) == text

    def test_empty_string_returns_empty(self):
        assert ensure_complete_sentence("") == ""

    def test_whitespace_only_returns_empty(self):
        # rstrip de espacios devuelve cadena vacia
        result = ensure_complete_sentence("   ")
        assert result == ""

    def test_no_sentence_end_returns_original(self):
        # Texto muy corto sin punto — no hay suficiente para truncar en la mitad
        text = "Hola"
        result = ensure_complete_sentence(text)
        assert result == text

    def test_trailing_whitespace_stripped(self):
        text = "La volatilidad es alta.   "
        result = ensure_complete_sentence(text)
        assert result == "La volatilidad es alta."

    def test_multiple_sentences_truncates_at_last_complete(self):
        full = "Primera oracion. Segunda oracion. Tercera oracion incompleta sin"
        result = ensure_complete_sentence(full)
        assert result.endswith(".")
        # Debe truncar en alguno de los dos puntos anteriores
        assert "oracion." in result

    def test_regression_mid_sentence_truncation(self):
        """Regresion: respuestas del LLM cortadas por max_tokens no muestran frases incompletas."""
        truncated = (
            "Tesla es una empresa de vehiculos electricos fundada en 2003. "
            "En 2023, reporto ingresos de 97.690 millones y un beneficio neto de"
        )
        result = ensure_complete_sentence(truncated)
        assert result.endswith(".")
        assert not result.endswith("de")
        assert "2003." in result or "2023." in result


# ---------------------------------------------------------------------------
# Chatbot general — no inventa datos
# ---------------------------------------------------------------------------


class TestGeneralChatNoInventedData:
    def test_rejection_for_recommendation(self):
        from luzia_finance.llm.general_chat import chat_general

        resp = chat_general(
            question="Deberia comprar Tesla ahora?",
            history=[],
            active_result=None,
            intent="recommendation",
        )
        lower = resp.lower()
        assert "recomend" in lower or "alcance" in lower or "asesoram" in lower

    def test_rejection_for_price_prediction(self):
        from luzia_finance.llm.general_chat import chat_general

        resp = chat_general(
            question="Cuanto valdra Apple en un mes?",
            history=[],
            active_result=None,
            intent="price_prediction",
        )
        lower = resp.lower()
        assert "predicc" in lower or "precio" in lower or "no real" in lower

    def test_rejection_for_out_of_scope(self):
        from luzia_finance.llm.general_chat import chat_general

        resp = chat_general(
            question="Cuanto cuesta un kilo de pan?",
            history=[],
            active_result=None,
            intent="out_of_scope",
        )
        lower = resp.lower()
        assert "alcance" in lower or "especializado" in lower or "fuera" in lower
