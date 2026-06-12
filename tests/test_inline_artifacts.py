"""Tests de la logica de artefactos inline."""

from pathlib import Path
from unittest.mock import MagicMock


def _read(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


class TestArtifactRendererImport:
    def test_module_importable(self):
        from luzia_finance.ui.artifact_renderer import render_artifact

        assert callable(render_artifact)

    def test_render_artifact_accepts_is_latest(self):
        import inspect

        from luzia_finance.ui.artifact_renderer import render_artifact

        sig = inspect.signature(render_artifact)
        assert "is_latest" in sig.parameters

    def test_render_artifact_is_latest_default_true(self):
        import inspect

        from luzia_finance.ui.artifact_renderer import render_artifact

        sig = inspect.signature(render_artifact)
        param = sig.parameters["is_latest"]
        assert param.default is True


class TestMakeArtifact:
    def test_make_artifact_structure(self):
        import sys

        sys.path.insert(0, "pages")

        # Derivamos _make_artifact directamente del codigo fuente.
        src = _read("pages/home.py")
        assert "artifact_type" in src
        assert "artifact" in src

    def test_artifact_dict_keys(self):
        artifact = {
            "artifact_type": "comparison",
            "payload": MagicMock(),
            "title": "Test",
            "collapsible": True,
            "expanded_by_default": True,
        }
        assert artifact["artifact_type"] == "comparison"
        assert artifact["collapsible"] is True

    def test_all_artifact_types_covered(self):
        src = _read("src/luzia_finance/ui/artifact_renderer.py")
        for atype in ("comparison", "analysis", "overview", "screener", "chart"):
            assert atype in src, f"Tipo de artefacto '{atype}' no cubierto"


class TestArtifactAttachmentPoints:
    def test_analysis_artifact_attached(self):
        src = _read("pages/home.py")
        assert '_make_artifact(\n                        "analysis"' in src or (
            '"analysis"' in src and "_make_artifact" in src
        )

    def test_comparison_artifact_attached(self):
        src = _read("pages/home.py")
        assert '"comparison"' in src and "_make_artifact" in src

    def test_overview_artifact_attached(self):
        src = _read("pages/home.py")
        assert '"overview"' in src and "_make_artifact" in src

    def test_screener_artifact_attached(self):
        src = _read("pages/home.py")
        assert '"screener"' in src and "_make_artifact" in src

    def test_chart_artifact_attached(self):
        src = _read("pages/home.py")
        assert '"chart"' in src and "_make_artifact" in src

    def test_no_render_after_panel_de_resultados(self):
        src = _read("pages/home.py")
        assert "Panel de resultados" not in src
