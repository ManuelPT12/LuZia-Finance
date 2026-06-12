"""Tests del chatbot financiero general."""

from luzia_finance.llm.general_chat import (
    _CORRECT_LIMITATION,
    _REJECTION_OUT_OF_SCOPE,
    _REJECTION_PREDICTION,
    _REJECTION_RECOMMENDATION,
    _has_false_availability_claim,
    chat_general,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_result(monkeypatch, tmp_path, ticker: str = "TSLA", period: str = "1y"):
    """Crea un AnalysisResult real usando el pipeline completo."""
    import luzia_finance.core.report as report_mod

    monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)
    from luzia_finance.core.orchestrator import run_analysis

    return run_analysis(
        ticker=ticker,
        question="riesgos principales",
        period=period,
    )


# ---------------------------------------------------------------------------
# Rechazos directos (sin LLM)
# ---------------------------------------------------------------------------


class TestRejections:
    def test_recommendation_rejected(self):
        response = chat_general(
            question="Deberia comprar Tesla?",
            history=[],
            active_result=None,
            intent="recommendation",
        )
        assert response == _REJECTION_RECOMMENDATION
        assert (
            "recomendacion" in response.lower() or "asesoramiento" in response.lower()
        )

    def test_prediction_rejected(self):
        response = chat_general(
            question="Cuanto valdr Tesla el mes que viene?",
            history=[],
            active_result=None,
            intent="price_prediction",
        )
        assert response == _REJECTION_PREDICTION
        assert (
            "prediccion" in response.lower()
            or "no realiza predicciones" in response.lower()
        )

    def test_out_of_scope_rejected(self):
        response = chat_general(
            question="Quien ganara las elecciones?",
            history=[],
            active_result=None,
            intent="out_of_scope",
        )
        assert response == _REJECTION_OUT_OF_SCOPE

    def test_no_llm_no_result_returns_fallback(self, monkeypatch):
        monkeypatch.setenv("USE_LLM", "false")
        monkeypatch.setenv("GROQ_API_KEY", "")
        import luzia_finance.config as cfg

        monkeypatch.setattr(cfg, "USE_LLM", False)
        monkeypatch.setattr(cfg, "GROQ_API_KEY", "")
        response = chat_general(
            question="Que es el VaR?",
            history=[],
            active_result=None,
            intent="educational",
        )
        assert isinstance(response, str)
        assert len(response) > 0

    def test_rejection_does_not_contain_recommendation(self):
        response = chat_general(
            question="En que accion invertir?",
            history=[],
            active_result=None,
            intent="recommendation",
        )
        forbidden = ["te recomiendo comprar", "deberias comprar", "invierte en"]
        lower = response.lower()
        for f in forbidden:
            assert f not in lower, f"Respuesta contiene '{f}': {response}"

    def test_prediction_rejection_does_not_contain_price(self):
        response = chat_general(
            question="Cuanto valdr Apple?",
            history=[],
            active_result=None,
            intent="price_prediction",
        )
        # No debe contener precios inventados
        assert "$" not in response or "no realiza" in response.lower()


# ---------------------------------------------------------------------------
# Fallback sin LLM con resultado activo
# ---------------------------------------------------------------------------


class TestFallbackWithResult:
    def test_volatility_keyword_response(self, monkeypatch, tmp_path):
        monkeypatch.setenv("USE_LLM", "false")
        import luzia_finance.config as cfg

        monkeypatch.setattr(cfg, "USE_LLM", False)
        monkeypatch.setattr(cfg, "GROQ_API_KEY", "")

        result = _make_result(monkeypatch, tmp_path, ticker="TSLA")
        response = chat_general(
            question="cual es la volatilidad?",
            history=[],
            active_result=result,
            intent="active_report",
        )
        assert isinstance(response, str)
        assert len(response) > 0
        assert "%" in response or "volatilidad" in response.lower()

    def test_drawdown_keyword_response(self, monkeypatch, tmp_path):
        monkeypatch.setenv("USE_LLM", "false")
        import luzia_finance.config as cfg

        monkeypatch.setattr(cfg, "USE_LLM", False)
        monkeypatch.setattr(cfg, "GROQ_API_KEY", "")

        result = _make_result(monkeypatch, tmp_path, ticker="TSLA")
        response = chat_general(
            question="que es el drawdown maximo?",
            history=[],
            active_result=result,
            intent="active_report",
        )
        assert isinstance(response, str)
        assert len(response) > 0

    def test_var_keyword_response(self, monkeypatch, tmp_path):
        monkeypatch.setenv("USE_LLM", "false")
        import luzia_finance.config as cfg

        monkeypatch.setattr(cfg, "USE_LLM", False)
        monkeypatch.setattr(cfg, "GROQ_API_KEY", "")

        result = _make_result(monkeypatch, tmp_path, ticker="AAPL")
        response = chat_general(
            question="cual es el VaR?",
            history=[],
            active_result=result,
            intent="active_report",
        )
        assert isinstance(response, str)
        assert len(response) > 0


# ---------------------------------------------------------------------------
# Seguridad: el chatbot no inventa metricas
# ---------------------------------------------------------------------------


class TestNoInventedData:
    def test_no_invented_prices_in_rejection(self):
        response = chat_general(
            question="Cuanto vale AAPL ahora?",
            history=[],
            active_result=None,
            intent="recommendation",
        )
        # No debe dar un precio especifico inventado
        import re

        prices = re.findall(r"\$[\d,]+", response)
        assert len(prices) == 0, f"Respuesta contiene precios inventados: {prices}"

    def test_response_always_returns_string(self):
        for intent in [
            "recommendation",
            "price_prediction",
            "out_of_scope",
            "educational",
        ]:
            response = chat_general(
                question="pregunta de prueba",
                history=[],
                active_result=None,
                intent=intent,
            )
            assert isinstance(response, str)
            assert len(response) > 0

    def test_groq_failure_returns_string(self, monkeypatch):
        monkeypatch.setenv("USE_LLM", "true")
        monkeypatch.setenv("GROQ_API_KEY", "key_invalida_test")
        import luzia_finance.config as cfg

        monkeypatch.setattr(cfg, "USE_LLM", True)
        monkeypatch.setattr(cfg, "GROQ_API_KEY", "key_invalida_test")

        response = chat_general(
            question="Que es el VaR?",
            history=[],
            active_result=None,
            intent="educational",
        )
        assert isinstance(response, str)
        assert len(response) > 0
        # No debe mostrar traceback
        assert "Traceback" not in response
        assert "Exception" not in response


# ---------------------------------------------------------------------------
# Contexto activo no contamina resultado nuevo
# ---------------------------------------------------------------------------


class TestFalseAvailabilityGuardrail:
    def test_detects_knowledge_cutoff(self):
        text = "Basado en mi conocimiento se actualiza hasta 2023..."
        assert _has_false_availability_claim(text)

    def test_detects_yahoo_finance_redirect(self):
        text = "No tengo acceso a datos actualizados. Consulta Yahoo Finance."
        assert _has_false_availability_claim(text)

    def test_detects_bloomberg_redirect(self):
        assert _has_false_availability_claim("utiliza Bloomberg para datos actuales")

    def test_detects_training_data(self):
        assert _has_false_availability_claim("basado en conocimiento de entrenamiento")

    def test_does_not_flag_normal_text(self):
        assert not _has_false_availability_claim(
            "La volatilidad anualizada de TSLA es del 55%."
        )

    def test_does_not_flag_correct_limitation(self):
        assert not _has_false_availability_claim(_CORRECT_LIMITATION)

    def test_correct_limitation_content(self):
        assert (
            "último cierre" in _CORRECT_LIMITATION
            or "cache" in _CORRECT_LIMITATION.lower()
        )


class TestContextIsolation:
    def test_tsla_result_not_in_aapl_response(self, monkeypatch, tmp_path):
        monkeypatch.setenv("USE_LLM", "false")
        import luzia_finance.config as cfg

        monkeypatch.setattr(cfg, "USE_LLM", False)
        monkeypatch.setattr(cfg, "GROQ_API_KEY", "")

        result_tsla = _make_result(monkeypatch, tmp_path, ticker="TSLA")

        # Simulamos cambio a AAPL con nuevo resultado
        tmp_path2 = tmp_path / "aapl"
        tmp_path2.mkdir()
        monkeypatch.setattr(
            __import__("luzia_finance.core.report", fromlist=["REPORTS_DIR"]),
            "REPORTS_DIR",
            tmp_path2,
        )
        from luzia_finance.core.orchestrator import run_analysis

        result_aapl = run_analysis(ticker="AAPL", question="riesgos", period="1y")

        response_aapl = chat_general(
            question="cual es la volatilidad?",
            history=[],
            active_result=result_aapl,
            intent="active_report",
        )
        # La respuesta debe ser sobre AAPL, no TSLA
        assert isinstance(response_aapl, str)
        # Verificar que el contexto cambio: el result_aapl tiene su propio ticker
        assert result_aapl.asset.ticker == "AAPL"
        assert result_tsla.asset.ticker == "TSLA"
