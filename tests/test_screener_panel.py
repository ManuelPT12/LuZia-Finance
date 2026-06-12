"""Tests de estructura del panel del screener y su wiring (Etapa 7)."""

import ast
from pathlib import Path


def _read(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


class TestPanel:
    def test_panel_valid(self):
        ast.parse(_read("src/luzia_finance/ui/screener_panel.py"))

    def test_render_function(self):
        assert "def render_screener" in _read("src/luzia_finance/ui/screener_panel.py")

    def test_disclaimer(self):
        src = _read("src/luzia_finance/ui/screener_panel.py")
        assert "no constituye una recomendación" in src.lower()

    def test_no_forbidden_titles(self):
        src = _read("src/luzia_finance/ui/screener_panel.py").lower()
        for forbidden in (
            "mejores inversiones",
            "acciones para comprar",
            "cartera sugerida",
        ):
            assert forbidden not in src

    def test_uses_educational_title(self):
        src = _read("src/luzia_finance/ui/screener_panel.py").lower()
        assert "screener educativo" in src or "ranking historico" in src

    def test_shows_balanced_formula(self):
        src = _read("src/luzia_finance/ui/screener_panel.py")
        assert "balanced_score =" in src

    def test_shows_excluded(self):
        src = _read("src/luzia_finance/ui/screener_panel.py")
        assert "excluidos" in src.lower() or "result.excluded" in src

    def test_has_charts(self):
        src = _read("src/luzia_finance/ui/screener_panel.py")
        assert "plotly_chart" in src


class TestHomeWiring:
    def test_home_imports_screener(self):
        # render_screener se usa en artifact_renderer; process_screener_turn en home.py.
        assert "render_screener" in _read("src/luzia_finance/ui/artifact_renderer.py")
        assert "process_screener_turn" in _read("pages/home.py")

    def test_home_screener_view(self):
        src = _read("pages/home.py")
        assert '"screener"' in src

    def test_navigation_four_pages(self):
        assert _read("app.py").count("st.Page(") == 4
