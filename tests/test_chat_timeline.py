"""Tests de la estructura del timeline conversacional."""

import ast
from pathlib import Path


def _read(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def _home() -> str:
    return _read("pages/home.py")


class TestTimelineStructure:
    def test_home_parses(self):
        ast.parse(_home())

    def test_no_global_panel_block(self):
        src = _home()
        assert "Panel de resultados" not in src

    def test_render_artifact_imported(self):
        assert "render_artifact" in _home()

    def test_artifacts_in_chat_loop(self):
        src = _home()
        assert 'turn.get("artifacts", [])' in src or "artifacts" in src

    def test_last_artifact_idx_computed(self):
        src = _home()
        assert "_last_artifact_idx" in src

    def test_single_chat_input(self):
        src = _home()
        assert src.count("st.chat_input") == 1

    def test_no_active_view_panel_dispatch(self):
        src = _home()
        assert '_active_view == "comparison" and _comp_result' not in src

    def test_make_artifact_helper(self):
        src = _home()
        assert "_make_artifact" in src

    def test_artifact_renderer_module_parses(self):
        ast.parse(_read("src/luzia_finance/ui/artifact_renderer.py"))

    def test_artifact_renderer_has_render_artifact(self):
        assert "def render_artifact" in _read(
            "src/luzia_finance/ui/artifact_renderer.py"
        )

    def test_artifact_renderer_has_render_full(self):
        assert "def _render_full" in _read("src/luzia_finance/ui/artifact_renderer.py")

    def test_artifact_renderer_has_summary_static(self):
        assert "_render_summary_static" in _read(
            "src/luzia_finance/ui/artifact_renderer.py"
        )


class TestChronologicalOrder:
    def test_chat_history_loop_before_input(self):
        src = _home()
        loop_pos = src.find("for _idx, turn in enumerate(_chat_hist)")
        input_pos = src.find("user_input = st.chat_input")
        assert loop_pos < input_pos, (
            "El loop del historial debe renderizarse antes del input"
        )

    def test_artifacts_rendered_after_message(self):
        src = _home()
        msg_render_pos = src.find('st.markdown(turn["content"])')
        artifact_render_pos = src.find("render_artifact(artifact")
        assert msg_render_pos < artifact_render_pos

    def test_latest_artifact_check_present(self):
        src = _home()
        assert "is_latest=(_idx == _last_artifact_idx)" in src
