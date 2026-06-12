"""Tests de pulido de UI: sidebar limpia, hero único, placeholder y render."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent

_DEFAULTS = {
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


def _home():
    at = AppTest.from_file(str(ROOT / "pages" / "home.py"), default_timeout=60)
    for k, v in _DEFAULTS.items():
        at.session_state[k] = v
    return at.run()


class TestPages:
    def test_four_pages_render(self):
        for page in (
            "app.py",
            "pages/home.py",
            "pages/manual_analysis.py",
            "pages/history.py",
            "pages/methodology.py",
        ):
            at = AppTest.from_file(str(ROOT / page), default_timeout=60).run()
            assert not at.exception, f"{page} lanzó excepción: {at.exception}"


class TestSidebar:
    def test_sidebar_has_no_rag_corpus_block(self):
        src = (ROOT / "app.py").read_text(encoding="utf-8")
        assert "Corpus RAG" not in src

    def test_sidebar_shows_system_state(self):
        src = (ROOT / "app.py").read_text(encoding="utf-8")
        assert "Estado del sistema" in src
        assert "SEC EDGAR" in src


class TestHomeStructure:
    def test_placeholder_is_conversational(self):
        src = (ROOT / "pages" / "home.py").read_text(encoding="utf-8")
        assert "Pregunta por una empresa, ETF, materia prima o concepto" in src
        assert "Analiza [empresa] en [periodo]" not in src

    def test_single_hero_no_long_disclaimer(self):
        # El hero ya no arrastra el disclaimer largo.
        src = (ROOT / "pages" / "home.py").read_text(encoding="utf-8")
        assert (
            'render_hero(\n    "LuzIA Finance",\n    '
            '"Asistente educativo para el análisis financiero",' in src
        )

    def test_home_renders_clean(self):
        at = _home()
        assert not at.exception
