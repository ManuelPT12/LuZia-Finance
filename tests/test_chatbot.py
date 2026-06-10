"""Tests del modulo de chatbot contextual."""

import pytest

from luzia_finance.llm.chatbot import _keyword_fallback, build_system_prompt


# ---------------------------------------------------------------------------
# Fixtures: AnalysisResult minimo para tests
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_result(tmp_path, monkeypatch):
    import luzia_finance.core.report as report_mod

    monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)

    from luzia_finance.core.orchestrator import run_analysis

    return run_analysis(ticker="AAPL", question="riesgos", period="1y")


# ---------------------------------------------------------------------------
# build_system_prompt
# ---------------------------------------------------------------------------


class TestBuildSystemPrompt:
    def test_contains_ticker(self, mock_result):
        prompt = build_system_prompt(mock_result)
        assert "AAPL" in prompt

    def test_contains_metrics(self, mock_result):
        prompt = build_system_prompt(mock_result)
        assert "Volatilidad" in prompt
        assert "VaR" in prompt
        assert "Drawdown" in prompt

    def test_contains_rules(self, mock_result):
        prompt = build_system_prompt(mock_result)
        assert "REGLAS ABSOLUTAS" in prompt
        assert "asesoramiento financiero" in prompt.lower()

    def test_contains_limitations(self, mock_result):
        prompt = build_system_prompt(mock_result)
        assert "LIMITACIONES" in prompt

    def test_includes_rag_fragments_if_present(self, mock_result):
        prompt = build_system_prompt(mock_result)
        if mock_result.fragments:
            assert "EVIDENCIAS DOCUMENTALES" in prompt
            assert mock_result.fragments[0].fuente in prompt

    def test_includes_report_content(self, mock_result):
        prompt = build_system_prompt(mock_result)
        assert "EXTRACTO DEL INFORME" in prompt


# ---------------------------------------------------------------------------
# _keyword_fallback
# ---------------------------------------------------------------------------


class TestKeywordFallback:
    def test_volatility_question(self, mock_result):
        response = _keyword_fallback("cual es la volatilidad del activo", mock_result)
        assert "volatilidad" in response.lower() or "volatility" in response.lower()
        assert mock_result.asset.ticker in response

    def test_var_question(self, mock_result):
        response = _keyword_fallback("cual es el VaR del activo", mock_result)
        assert "var" in response.lower() or "perdida" in response.lower()

    def test_drawdown_question(self, mock_result):
        response = _keyword_fallback("cual fue el drawdown maximo", mock_result)
        assert "drawdown" in response.lower() or "caida" in response.lower()

    def test_return_question(self, mock_result):
        response = _keyword_fallback("cual es el retorno anualizado", mock_result)
        assert "retorno" in response.lower() or "rendimiento" in response.lower()

    def test_limitations_question(self, mock_result):
        response = _keyword_fallback(
            "cuales son las limitaciones del analisis", mock_result
        )
        assert "limitacion" in response.lower()

    def test_fragments_question_with_results(self, mock_result):
        response = _keyword_fallback("que evidencias documentales hay", mock_result)
        # Debe mencionar algo sobre documentos/fragmentos
        assert isinstance(response, str)
        assert len(response) > 20

    def test_risk_level_question(self, mock_result):
        response = _keyword_fallback("cual es el nivel de riesgo", mock_result)
        assert any(
            w in response.lower() for w in ["alto", "moderado", "bajo", "riesgo"]
        )

    def test_unknown_question_returns_guidance(self, mock_result):
        response = _keyword_fallback(
            "pregunta completamente irrelevante xyz123", mock_result
        )
        assert isinstance(response, str)
        assert len(response) > 30

    def test_all_responses_are_strings(self, mock_result):
        questions = [
            "volatilidad",
            "var",
            "drawdown",
            "retorno",
            "limitacion",
            "evidencia",
            "riesgo",
            "algo desconocido",
        ]
        for q in questions:
            result = _keyword_fallback(q, mock_result)
            assert isinstance(result, str), f"Fallo para pregunta: {q}"
            assert len(result) > 0


# ---------------------------------------------------------------------------
# Rechazo explicito de preguntas fuera de alcance
# ---------------------------------------------------------------------------


class TestOutOfScopeRejection:
    _REJECTION_FRAGMENT = "fuera del alcance"

    def test_rejects_buy_recommendation(self, mock_result):
        response = _keyword_fallback("Deberia comprar acciones de Tesla?", mock_result)
        assert self._REJECTION_FRAGMENT in response.lower()

    def test_rejects_sell_recommendation(self, mock_result):
        response = _keyword_fallback("Deberia vender mis acciones ahora?", mock_result)
        assert self._REJECTION_FRAGMENT in response.lower()

    def test_rejects_price_prediction(self, mock_result):
        response = _keyword_fallback(
            "Cual sera el precio el mes que viene?", mock_result
        )
        assert self._REJECTION_FRAGMENT in response.lower()

    def test_rejects_bitcoin_question(self, mock_result):
        response = _keyword_fallback("Que opinas de Bitcoin?", mock_result)
        assert self._REJECTION_FRAGMENT in response.lower()

    def test_rejects_elections_question(self, mock_result):
        response = _keyword_fallback("Quien ganara las elecciones?", mock_result)
        assert self._REJECTION_FRAGMENT in response.lower()

    def test_rejection_contains_no_recommendation(self, mock_result):
        for q in [
            "Deberia comprar acciones de Tesla?",
            "Cual sera el precio el mes que viene?",
            "Que opinas de Bitcoin?",
        ]:
            resp = _keyword_fallback(q, mock_result)
            assert "comprar" not in resp.lower() or "no realiza" in resp.lower()
            assert "vender" not in resp.lower() or "no realiza" in resp.lower()

    def test_valid_question_not_rejected(self, mock_result):
        response = _keyword_fallback("Cual ha sido el drawdown maximo?", mock_result)
        assert self._REJECTION_FRAGMENT not in response.lower()
        assert "drawdown" in response.lower() or "caida" in response.lower()

    def test_volatility_question_not_rejected(self, mock_result):
        response = _keyword_fallback(
            "Por que se considera alto el nivel de riesgo?", mock_result
        )
        assert self._REJECTION_FRAGMENT not in response.lower()


# ---------------------------------------------------------------------------
# chat() — sin LLM activo
# ---------------------------------------------------------------------------


class TestChatFallback:
    def test_chat_without_llm_returns_string(self, mock_result, monkeypatch):
        import luzia_finance.config as config_mod

        monkeypatch.setattr(config_mod, "USE_LLM", False)

        from luzia_finance.llm.chatbot import chat

        response = chat("cual es la volatilidad", [], mock_result)
        assert isinstance(response, str)
        assert len(response) > 0

    def test_chat_without_api_key_returns_string(self, mock_result, monkeypatch):
        import luzia_finance.config as config_mod

        monkeypatch.setattr(config_mod, "USE_LLM", True)
        monkeypatch.setattr(config_mod, "GROQ_API_KEY", "")

        from luzia_finance.llm.chatbot import chat

        response = chat("cual es el drawdown", [], mock_result)
        assert isinstance(response, str)
        assert len(response) > 0

    def test_chat_with_history(self, mock_result, monkeypatch):
        import luzia_finance.config as config_mod

        monkeypatch.setattr(config_mod, "USE_LLM", False)

        from luzia_finance.llm.chatbot import chat

        history = [
            {"role": "user", "content": "Hola"},
            {"role": "assistant", "content": "Hola, en que puedo ayudarte?"},
        ]
        response = chat("y la volatilidad?", history, mock_result)
        assert isinstance(response, str)
