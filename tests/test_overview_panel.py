"""Tests de estructura del panel de overview y su wiring (Etapa 6)."""

import ast
from pathlib import Path


def _read(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


class TestPanelModule:
    def test_panel_is_valid(self):
        ast.parse(_read("src/luzia_finance/ui/overview_panel.py"))

    def test_panel_has_render_overview(self):
        assert "def render_overview" in _read("src/luzia_finance/ui/overview_panel.py")

    def test_panel_has_disclaimer(self):
        src = _read("src/luzia_finance/ui/overview_panel.py")
        assert "no constituye asesoramiento financiero" in src.lower()

    def test_panel_warns_not_realtime(self):
        src = _read("src/luzia_finance/ui/overview_panel.py")
        assert "intradía" in src.lower()

    def test_panel_renders_news_ids(self):
        src = _read("src/luzia_finance/ui/overview_panel.py")
        assert "item.id" in src

    def test_panel_has_price_chart(self):
        src = _read("src/luzia_finance/ui/overview_panel.py")
        assert "price_chart" in src


class TestHomeWiring:
    def test_home_imports_overview(self):
        # render_overview se usa en artifact_renderer; process_overview_turn en home.py.
        assert "render_overview" in _read("src/luzia_finance/ui/artifact_renderer.py")
        assert "process_overview_turn" in _read("pages/home.py")

    def test_home_overview_view(self):
        src = _read("pages/home.py")
        assert '"overview"' in src

    def test_news_page_deleted(self):
        assert not Path("pages/news.py").exists()

    def test_navigation_still_four_pages(self):
        assert _read("app.py").count("st.Page(") == 4
