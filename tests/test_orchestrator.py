import pytest
from luzia_finance.core.orchestrator import OrchestratorError, run


class TestRunHappyPath:
    def test_known_ticker_generates_report(self, tmp_path, monkeypatch):
        import luzia_finance.core.report as report_mod

        monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)

        result = run(ticker="AAPL", question="cuales son los riesgos", period="1y")

        assert result.exists()
        assert result.name == "report.md"

    def test_report_contains_expected_sections(self, tmp_path, monkeypatch):
        import luzia_finance.core.report as report_mod

        monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)

        result = run(ticker="AAPL", question="analisis general", period="1y")
        content = result.read_text(encoding="utf-8")

        assert "AAPL" in content
        assert "Apple" in content
        assert "Metricas de riesgo" in content
        assert "Riesgos identificados" in content
        assert "Nivel de confianza" in content
        assert "limitaciones" in content.lower()
        assert "recomendacion de inversion" in content

    def test_report_does_not_contain_forbidden_content(self, tmp_path, monkeypatch):
        import luzia_finance.core.report as report_mod

        monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)

        result = run(ticker="AAPL", question="analisis general", period="1y")
        content = result.read_text(encoding="utf-8").lower()

        import re

        # Solo la palabra exacta, no substrings como "ventas" (ingresos) o "compras" (adquisiciones)
        assert not re.search(r"\bcompra\b", content)
        assert not re.search(r"\bventa\b", content)
        # "prediccion" aparece en contexto negativo correcto ("no constituye prediccion")
        assert "predice" not in content
        assert "precio futuro" not in content

    def test_unknown_ticker_generates_report_with_warning(self, tmp_path, monkeypatch):
        import luzia_finance.core.report as report_mod

        monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)

        result = run(ticker="XYZ999", question="analisis general", period="6m")
        content = result.read_text(encoding="utf-8")

        assert result.exists()
        assert "XYZ999" in content
        assert "simulados" in content.lower()

    def test_metrics_are_deterministic(self, tmp_path, monkeypatch):
        import luzia_finance.core.report as report_mod

        monkeypatch.setattr(report_mod, "REPORTS_DIR", tmp_path)

        r1 = run(ticker="MSFT", question="riesgos", period="1y")
        r2 = run(ticker="MSFT", question="riesgos", period="1y")

        c1 = r1.read_text(encoding="utf-8")
        c2 = r2.read_text(encoding="utf-8")

        # Metricas identicas aunque el timestamp difiera
        import re

        def extract_metrics(text: str) -> list[str]:
            return re.findall(r"\d+\.\d+\s*%", text)

        assert extract_metrics(c1) == extract_metrics(c2)


class TestRunValidationErrors:
    def test_empty_ticker_raises(self):
        with pytest.raises(OrchestratorError):
            run(ticker="", question="pregunta", period="1y")

    def test_invalid_period_raises(self):
        with pytest.raises(OrchestratorError):
            run(ticker="AAPL", question="pregunta", period="abc")

    def test_empty_question_raises(self):
        with pytest.raises(OrchestratorError):
            run(ticker="AAPL", question="", period="1y")

    def test_invalid_ticker_raises(self):
        with pytest.raises(OrchestratorError):
            run(ticker="AA PL", question="pregunta", period="1y")
