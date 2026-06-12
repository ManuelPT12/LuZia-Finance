"""Tests de navegacion: estructura de app.py y paginas registradas."""

import ast
from pathlib import Path


def _read(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# app.py — entry point
# ---------------------------------------------------------------------------


class TestAppEntryPoint:
    def test_app_is_syntactically_valid(self):
        ast.parse(_read("app.py"))

    def test_app_uses_st_navigation(self):
        assert "st.navigation" in _read("app.py")

    def test_app_calls_pg_run(self):
        assert "pg.run()" in _read("app.py")

    def test_app_has_exactly_four_pages(self):
        assert _read("app.py").count("st.Page(") == 4

    def test_app_has_one_default_page(self):
        assert _read("app.py").count("default=True") == 1

    def test_app_registers_inicio(self):
        src = _read("app.py")
        assert "home.py" in src
        assert '"Inicio"' in src

    def test_app_registers_analisis_manual(self):
        src = _read("app.py")
        assert "manual_analysis.py" in src
        assert "Análisis manual" in src

    def test_app_registers_mis_analisis(self):
        src = _read("app.py")
        assert "history.py" in src
        assert "Mis análisis" in src

    def test_app_registers_metodologia(self):
        src = _read("app.py")
        assert "methodology.py" in src
        assert "Metodología" in src

    def test_stubs_not_in_navigation(self):
        page_lines = [
            line for line in _read("app.py").splitlines() if "st.Page(" in line
        ]
        joined = " ".join(page_lines)
        assert "assistant.py" not in joined
        assert "analyze.py" not in joined
        assert "news.py" not in joined

    def test_app_does_not_contain_render_hero(self):
        """app.py debe ser entry point puro, sin logica de pagina."""
        assert "render_hero" not in _read("app.py")

    def test_app_does_not_contain_chat_input(self):
        assert "chat_input" not in _read("app.py")

    def test_app_has_set_page_config(self):
        assert "set_page_config" in _read("app.py")

    def test_app_has_inject_css(self):
        assert "inject_css" in _read("app.py")


# ---------------------------------------------------------------------------
# Stubs eliminados
# ---------------------------------------------------------------------------


class TestStubsDeleted:
    def test_assistant_stub_deleted(self):
        assert not Path("pages/assistant.py").exists(), (
            "pages/assistant.py debe estar eliminado"
        )

    def test_analyze_stub_deleted(self):
        assert not Path("pages/analyze.py").exists(), (
            "pages/analyze.py debe estar eliminado"
        )


# ---------------------------------------------------------------------------
# Paginas registradas existen
# ---------------------------------------------------------------------------


class TestRegisteredPagesExist:
    def test_home_exists(self):
        assert Path("pages/home.py").exists()

    def test_manual_analysis_exists(self):
        assert Path("pages/manual_analysis.py").exists()

    def test_history_exists(self):
        assert Path("pages/history.py").exists()

    def test_methodology_exists(self):
        assert Path("pages/methodology.py").exists()

    def test_home_is_syntactically_valid(self):
        ast.parse(_read("pages/home.py"))

    def test_manual_analysis_is_syntactically_valid(self):
        ast.parse(_read("pages/manual_analysis.py"))


# ---------------------------------------------------------------------------
# Tema CSS coherente
# ---------------------------------------------------------------------------


class TestCSSCoherence:
    def test_manual_analysis_has_inject_css(self):
        assert "inject_css" in _read("pages/manual_analysis.py")

    def test_history_has_inject_css(self):
        assert "inject_css" in _read("pages/history.py")

    def test_methodology_has_inject_css(self):
        assert "inject_css" in _read("pages/methodology.py")

    def test_manual_analysis_no_duplicate_sidebar_nav(self):
        """El sidebar nav manual ha sido eliminado de manual_analysis."""
        src = _read("pages/manual_analysis.py")
        # No debe tener el bloque de 4 page_links manuales
        assert src.count("st.page_link") <= 1

    def test_manual_analysis_no_manual_setup_logging(self):
        """setup_logging() debe estar solo en app.py."""
        src = _read("pages/manual_analysis.py")
        assert "setup_logging()" not in src


# ---------------------------------------------------------------------------
# home.py
# ---------------------------------------------------------------------------


class TestHomePage:
    def test_home_has_chat_input(self):
        assert "chat_input" in _read("pages/home.py")

    def test_home_has_render_hero(self):
        assert "render_hero" in _read("pages/home.py")

    def test_home_has_render_analysis(self):
        # render_analysis se usa en artifact_renderer, que home.py importa via render_artifact.
        assert "render_analysis" in _read("src/luzia_finance/ui/artifact_renderer.py")

    def test_home_has_render_comparison(self):
        assert "render_comparison" in _read("src/luzia_finance/ui/artifact_renderer.py")

    def test_home_does_not_call_set_page_config(self):
        assert "set_page_config" not in _read("pages/home.py")

    def test_home_does_not_call_inject_css(self):
        """CSS lo gestiona app.py; home.py no debe duplicarlo."""
        assert "inject_css" not in _read("pages/home.py")
