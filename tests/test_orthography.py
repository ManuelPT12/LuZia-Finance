"""Tests de regresión ortográfica: textos visibles con tilde y ñ correctas.

Combina comprobaciones sobre constantes de UI puras y el render real de la página
de Inicio (AppTest), evitando que reaparezcan textos sin acentuar en la interfaz.
"""

from pathlib import Path

from luzia_finance.ui.common import period_label

ROOT = Path(__file__).resolve().parent.parent

# Tokens ASCII que NO deben aparecer en textos visibles (sus formas con tilde sí).
FORBIDDEN = [
    "comparacion",
    "evolucion",
    "metricas",
    "metodologia",
    "cotizacion",
    "analisis",
]


class TestPeriodLabels:
    def test_years_accented(self):
        assert period_label("1y") == "1 año"
        assert period_label("2y") == "2 años"
        assert period_label("7y") == "7 años"

    def test_max_accented(self):
        assert period_label("max") == "Histórico completo"


class TestUIConstants:
    def test_chart_labels_accented(self):
        from luzia_finance.ui.comparison_panel import _CHART_LABELS

        joined = " ".join(_CHART_LABELS.values())
        assert "Evolución" in joined
        assert "Volatilidad móvil" in joined
        assert "Métricas" in joined
        assert "Evolucion" not in joined
        assert "Metricas" not in joined

    def test_investment_offer_accented(self):
        from luzia_finance.ui.screener_flow import _INVESTMENT_OFFER

        assert "rentabilidad histórica" in _INVESTMENT_OFFER
        assert "comparación" in _INVESTMENT_OFFER.lower()
        assert "inversion" not in _INVESTMENT_OFFER.lower()

    def test_metric_disclaimer_accented(self):
        from luzia_finance.comparison.service import _METRIC_DISCLAIMER

        assert "recomendación" in _METRIC_DISCLAIMER.lower()


class TestNavigationTitles:
    def test_app_titles_accented(self):
        src = (ROOT / "app.py").read_text(encoding="utf-8")
        assert '"Análisis manual"' in src
        assert '"Mis análisis"' in src
        assert '"Metodología y limitaciones"' in src
        assert "Analisis manual" not in src
        assert "Mis analisis" not in src
        assert "Metodologia" not in src


class TestRenderedHomeText:
    def _home_text(self):
        from streamlit.testing.v1 import AppTest

        defaults = {
            "chat_history": [],
            "analysis_result": None,
            "comparison_result": None,
            "comparison_assets": [],
            "comparison_period": None,
            "comparison_chart_types": [],
            "awaiting_comparison_assets": [],
            "overview_result": None,
            "overview_ticker": None,
            "overview_period": None,
            "overview_period_request": None,
            "screener_result": None,
            "screener_universe": None,
            "screener_criterion": None,
            "screener_period": None,
            "screener_top_n": 5,
            "active_view": "analysis",
            "analysis_inputs": None,
            "analysis_error": None,
            "run_analysis_params": None,
            "awaiting_period_for": None,
            "show_welcome": True,
        }
        at = AppTest.from_file(str(ROOT / "pages" / "home.py"), default_timeout=60)
        for k, v in defaults.items():
            at.session_state[k] = v
        at.run()
        parts = [m.value for m in at.markdown] + [c.value for c in at.caption]
        return " ".join(str(p) for p in parts).lower()

    def test_welcome_accented_present(self):
        text = self._home_text()
        for token in ("análisis", "gráficos", "años", "situación", "petróleo"):
            assert token in text

    def test_no_unaccented_tokens_in_home(self):
        text = self._home_text()
        for token in FORBIDDEN:
            assert token not in text, f"Token sin tilde visible en Inicio: {token}"
