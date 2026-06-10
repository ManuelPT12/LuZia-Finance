"""Tests de la capa adaptadora entre el orquestador y la UI web."""

import ast
from pathlib import Path

import pytest

from luzia_finance.core.analysis_result import AnalysisResult
from luzia_finance.core.orchestrator import OrchestratorError, run_analysis


# ---------------------------------------------------------------------------
# Smoke test de app.py
# ---------------------------------------------------------------------------


class TestAppSyntax:
    def test_app_is_syntactically_valid(self):
        app_path = Path(__file__).parent.parent / "app.py"
        assert app_path.exists(), "app.py no encontrado"
        source = app_path.read_text(encoding="utf-8")
        ast.parse(source)  # lanza SyntaxError si el archivo es invalido


# ---------------------------------------------------------------------------
# AnalysisResult — capa adaptadora
# ---------------------------------------------------------------------------


class TestAnalysisResult:
    def test_run_analysis_returns_analysis_result(self, tmp_path, monkeypatch):
        import luzia_finance.core.report as report_mod

        monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)

        result = run_analysis(
            ticker="AAPL", question="riesgos principales", period="1y"
        )

        assert isinstance(result, AnalysisResult)
        assert result.asset.ticker == "AAPL"
        assert result.report_path.exists()
        assert result.report_path.name == "report.md"

    def test_result_contains_metrics(self, tmp_path, monkeypatch):
        import luzia_finance.core.report as report_mod

        monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)

        result = run_analysis(ticker="AAPL", question="volatilidad", period="1y")

        assert result.metrics is not None
        assert isinstance(result.metrics.volatility_annualized, float)
        assert isinstance(result.metrics.var_95_hist, float)
        assert isinstance(result.metrics.max_drawdown, float)

    def test_result_data_source_is_populated(self, tmp_path, monkeypatch):
        import luzia_finance.core.report as report_mod

        monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)

        result = run_analysis(ticker="AAPL", question="riesgos", period="1y")

        assert result.data_source in ("yfinance", "cache", "simulados")

    def test_data_source_label_returns_string(self, tmp_path, monkeypatch):
        import luzia_finance.core.report as report_mod

        monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)

        result = run_analysis(ticker="AAPL", question="riesgos", period="1y")

        label = result.data_source_label()
        assert isinstance(label, str)
        assert len(label) > 0

    def test_on_step_callback_is_called(self, tmp_path, monkeypatch):
        import luzia_finance.core.report as report_mod

        monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)

        steps: list[str] = []
        run_analysis(
            ticker="AAPL",
            question="riesgos",
            period="1y",
            on_step=steps.append,
        )

        assert len(steps) > 0
        assert all(isinstance(s, str) for s in steps)


# ---------------------------------------------------------------------------
# Comportamiento cuando falla yfinance
# ---------------------------------------------------------------------------


class TestYfinanceFallback:
    def test_simulated_metrics_when_yfinance_fails(self, tmp_path, monkeypatch):
        import luzia_finance.core.report as report_mod
        import luzia_finance.market_data.fetcher as fetcher_mod
        from luzia_finance.market_data.fetcher import MarketDataError

        monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)
        monkeypatch.setattr(
            fetcher_mod,
            "_fetch_from_yfinance",
            lambda *a, **kw: (_ for _ in ()).throw(
                MarketDataError("mock fallo yfinance")
            ),
        )
        # Necesitamos que la cache tambien falle para este ticker
        import luzia_finance.market_data.cache as cache_mod

        monkeypatch.setattr(cache_mod, "_PRICES_CACHE_DIR", tmp_path / "empty_cache")

        result = run_analysis(ticker="AAPL", question="riesgos", period="1y")

        assert result.metrics.simulated is True
        assert result.data_source == "simulados"
        assert result.report_path.exists()

    def test_unknown_ticker_uses_simulated_metrics(self, tmp_path, monkeypatch):
        import luzia_finance.core.report as report_mod

        monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)

        result = run_analysis(ticker="XYZ999", question="analisis", period="1y")

        assert result.metrics.simulated is True
        assert result.data_source == "simulados"
        assert result.report_path.exists()


# ---------------------------------------------------------------------------
# Comportamiento cuando Groq no esta disponible (USE_LLM=false por defecto)
# ---------------------------------------------------------------------------


class TestLLMFallback:
    def test_report_generated_without_llm(self, tmp_path, monkeypatch):
        import luzia_finance.config as config_mod
        import luzia_finance.core.report as report_mod

        monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)
        # config.USE_LLM se carga en tiempo de importacion; parchear la variable directamente
        monkeypatch.setattr(config_mod, "USE_LLM", False)

        result = run_analysis(ticker="MSFT", question="riesgos cloud", period="1y")

        assert result.report_path.exists()
        assert result.llm_narrative == ""

    def test_report_generated_when_groq_key_missing(self, tmp_path, monkeypatch):
        import luzia_finance.core.report as report_mod

        monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)
        monkeypatch.setenv("USE_LLM", "true")
        monkeypatch.setenv("GROQ_API_KEY", "")

        result = run_analysis(ticker="MSFT", question="riesgos", period="1y")

        assert result.report_path.exists()


# ---------------------------------------------------------------------------
# Informe descargable
# ---------------------------------------------------------------------------


class TestDownloadable:
    def test_report_file_exists_and_is_nonempty(self, tmp_path, monkeypatch):
        import luzia_finance.core.report as report_mod

        monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)

        result = run_analysis(ticker="AAPL", question="riesgos", period="1y")

        assert result.report_path.exists()
        content = result.report_path.read_text(encoding="utf-8")
        assert len(content) > 100

    def test_chart_paths_are_paths(self, tmp_path, monkeypatch):
        import luzia_finance.core.report as report_mod

        monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)

        result = run_analysis(ticker="AAPL", question="riesgos", period="1y")

        for key, path in result.chart_paths.items():
            assert isinstance(key, str)
            assert isinstance(path, Path)


# ---------------------------------------------------------------------------
# Errores de validacion
# ---------------------------------------------------------------------------


class TestValidationErrors:
    def test_empty_ticker_raises_orchestrator_error(self):
        with pytest.raises(OrchestratorError):
            run_analysis(ticker="", question="riesgos", period="1y")

    def test_invalid_period_raises_orchestrator_error(self):
        with pytest.raises(OrchestratorError):
            run_analysis(ticker="AAPL", question="riesgos", period="abc")

    def test_empty_question_raises_orchestrator_error(self):
        with pytest.raises(OrchestratorError):
            run_analysis(ticker="AAPL", question="", period="1y")
