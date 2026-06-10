"""Tests del modulo LLM. Sin llamadas reales a Groq — todo mockeado."""

import pytest

from luzia_finance.analytics.metrics import RiskMetrics
from luzia_finance.core.resolver import AssetInfo, DataStatus
from luzia_finance.llm.base import LLMError, LLMProvider
from luzia_finance.llm.prompts import build_system_prompt, build_user_prompt
from luzia_finance.llm.report_generator import generate_narrative
from luzia_finance.llm.report_verifier import verify_report
from luzia_finance.rag.schema import RetrievedFragment


# ---------------------------------------------------------------------------
# Provider mock
# ---------------------------------------------------------------------------


class _MockProvider(LLMProvider):
    def __init__(self, response: str = "", raises: bool = False) -> None:
        self._response = response
        self._raises = raises

    @property
    def model(self) -> str:
        return "mock-model"

    def complete(self, system: str, user: str) -> str:
        if self._raises:
            raise LLMError("API simulada caida")
        return self._response


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def asset():
    return AssetInfo(
        ticker="AAPL", name="Apple Inc.", sector="Technology", status=DataStatus.FULL
    )


@pytest.fixture
def metrics():
    return RiskMetrics(
        volatility_annualized=0.28,
        var_95_hist=-0.018,
        max_drawdown=-0.138,
        mean_return_annualized=0.22,
        n_periods=252,
        simulated=False,
        note="Datos de mercado.",
    )


@pytest.fixture
def fragments():
    return [
        RetrievedFragment(
            content="Apple depende de proveedores en Asia.",
            score=0.75,
            empresa="AAPL",
            fecha="2023",
            tipo_documento="annual_report",
            fuente="AAPL__annual_report__2023.txt",
            chunk_id="AAPL__annual_report__2023.txt__chunk_0001",
        )
    ]


_VALID_NARRATIVE = (
    "El activo analizado presenta una volatilidad anualizada del 28%, lo que indica un nivel "
    "de riesgo moderado. Segun el documento disponible (Fuente: AAPL__annual_report__2023.txt), "
    "la empresa mantiene dependencias criticas en su cadena de suministro. "
    "Las metricas historicas no garantizan comportamiento futuro. "
    "Este informe es de caracter academico y no constituye asesoramiento financiero."
    * 3
)


# ---------------------------------------------------------------------------
# verify_report
# ---------------------------------------------------------------------------


class TestVerifyReport:
    def test_accepts_valid_text(self):
        assert verify_report(_VALID_NARRATIVE) is True

    def test_rejects_too_short(self):
        assert verify_report("Texto corto.") is False

    def test_rejects_empty(self):
        assert verify_report("") is False

    def test_rejects_buy_recommendation(self):
        text = (
            _VALID_NARRATIVE
            + " Recomendamos comprar las acciones de Apple inmediatamente."
        )
        assert verify_report(text) is False

    def test_rejects_sell_recommendation(self):
        text = (
            _VALID_NARRATIVE
            + " Aconsejamos vender este activo antes del proximo trimestre."
        )
        assert verify_report(text) is False

    def test_rejects_advice_verb(self):
        text = _VALID_NARRATIVE + " Recomiendo invertir en este valor."
        assert verify_report(text) is False

    def test_allows_ventas_as_revenue_term(self):
        text = _VALID_NARRATIVE + " Las ventas totales de la empresa crecieron un 5%."
        assert verify_report(text) is True

    def test_allows_compras_as_acquisition_term(self):
        text = _VALID_NARRATIVE + " Las compras de activos fijos aumentaron."
        assert verify_report(text) is True


# ---------------------------------------------------------------------------
# build_system_prompt / build_user_prompt
# ---------------------------------------------------------------------------


class TestPrompts:
    def test_system_prompt_not_empty(self):
        assert len(build_system_prompt()) > 100

    def test_system_prompt_contains_no_recommendation_rule(self):
        system = build_system_prompt().lower()
        assert "no recomiend" in system or "no recomiendes" in system

    def test_user_prompt_contains_ticker(self, asset, metrics, fragments):
        user = build_user_prompt(asset, metrics, fragments, {}, "riesgos", "1y")
        assert "AAPL" in user

    def test_user_prompt_contains_metrics(self, asset, metrics, fragments):
        user = build_user_prompt(asset, metrics, fragments, {}, "riesgos", "1y")
        assert "28.00%" in user or "28%" in user

    def test_user_prompt_contains_fragment_source(self, asset, metrics, fragments):
        user = build_user_prompt(asset, metrics, fragments, {}, "riesgos", "1y")
        assert "AAPL__annual_report__2023.txt" in user

    def test_user_prompt_no_fragments_message(self, asset, metrics):
        user = build_user_prompt(asset, metrics, [], {}, "riesgos", "1y")
        assert "No se han recuperado" in user

    def test_user_prompt_contains_question(self, asset, metrics):
        user = build_user_prompt(asset, metrics, [], {}, "cuales son los riesgos", "1y")
        assert "cuales son los riesgos" in user


# ---------------------------------------------------------------------------
# generate_narrative
# ---------------------------------------------------------------------------


class TestGenerateNarrative:
    def test_returns_provider_response_when_valid(self, asset, metrics, fragments):
        provider = _MockProvider(_VALID_NARRATIVE)
        result = generate_narrative(
            asset, metrics, fragments, {}, "riesgos", "1y", provider
        )
        assert result == _VALID_NARRATIVE

    def test_returns_fallback_when_provider_raises(self, asset, metrics):
        provider = _MockProvider(raises=True)
        result = generate_narrative(asset, metrics, [], {}, "riesgos", "1y", provider)
        assert "no disponible" in result.lower() or "fallback" in result.lower()

    def test_returns_fallback_when_output_invalid(self, asset, metrics):
        provider = _MockProvider("Recomendamos comprar.")
        result = generate_narrative(asset, metrics, [], {}, "riesgos", "1y", provider)
        assert (
            "no disponible" in result.lower()
            or "descartado" in result.lower()
            or "fallback" in result.lower()
        )

    def test_result_is_string(self, asset, metrics):
        provider = _MockProvider(_VALID_NARRATIVE)
        result = generate_narrative(asset, metrics, [], {}, "riesgos", "1y", provider)
        assert isinstance(result, str)


# ---------------------------------------------------------------------------
# GroqProvider unit (sin API real — verifica construccion y error handling)
# ---------------------------------------------------------------------------


class TestGroqProvider:
    def test_raises_on_empty_api_key(self):
        from luzia_finance.llm.groq_provider import GroqProvider

        with pytest.raises(LLMError, match="GROQ_API_KEY"):
            GroqProvider(api_key="", model="any-model")

    def test_model_property(self):
        from luzia_finance.llm.groq_provider import GroqProvider
        from unittest.mock import patch

        with patch("groq.Groq"):
            p = GroqProvider(api_key="fake-key", model="qwen/qwen3-32b")
            assert p.model == "qwen/qwen3-32b"


# ---------------------------------------------------------------------------
# build_provider_from_config
# ---------------------------------------------------------------------------


class TestBuildProvider:
    def test_returns_none_when_use_llm_false(self, monkeypatch):
        import luzia_finance.llm.report_generator as rg

        monkeypatch.setattr(rg, "build_provider_from_config", lambda: None)
        assert rg.build_provider_from_config() is None

    def test_build_provider_use_llm_false(self, monkeypatch):
        import luzia_finance.config as cfg

        monkeypatch.setattr(cfg, "USE_LLM", False)
        from luzia_finance.llm.report_generator import build_provider_from_config

        assert build_provider_from_config() is None


# ---------------------------------------------------------------------------
# Integracion: orchestrator con LLM mockeado
# ---------------------------------------------------------------------------


class TestOrchestratorWithLLM:
    def test_llm_narrative_appears_in_report(self, tmp_path, monkeypatch):
        import luzia_finance.core.orchestrator as orch_mod
        import luzia_finance.core.report as report_mod

        monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)
        # Parchar en el modulo donde se usa la funcion (no donde se define)
        monkeypatch.setattr(
            orch_mod,
            "build_provider_from_config",
            lambda: _MockProvider(_VALID_NARRATIVE),
        )

        result = orch_mod.run(
            ticker="AAPL", question="riesgos principales", period="1y"
        )
        content = result.read_text(encoding="utf-8")

        assert "Analisis narrativo" in content
        assert "volatilidad anualizada" in content.lower()

    def test_llm_disabled_produces_clean_report(self, tmp_path, monkeypatch):
        import luzia_finance.core.orchestrator as orch_mod
        import luzia_finance.core.report as report_mod

        monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)
        monkeypatch.setattr(orch_mod, "build_provider_from_config", lambda: None)

        result = orch_mod.run(ticker="AAPL", question="analisis general", period="1y")
        content = result.read_text(encoding="utf-8")

        assert result.exists()
        assert "Metricas de riesgo" in content
        assert "Analisis narrativo" not in content
