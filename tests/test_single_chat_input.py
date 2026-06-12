"""Tests de la restriccion de input unico."""

from pathlib import Path


def _read(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


class TestSingleInput:
    def test_home_has_exactly_one_chat_input(self):
        src = _read("pages/home.py")
        count = src.count("st.chat_input")
        assert count == 1, (
            f"Debe haber exactamente un st.chat_input, se encontraron {count}"
        )

    def test_input_placeholder_text(self):
        src = _read("pages/home.py")
        assert "Pregunta por una empresa" in src

    def test_no_chat_input_in_artifact_renderer(self):
        src = _read("src/luzia_finance/ui/artifact_renderer.py")
        assert "chat_input" not in src

    def test_no_chat_input_in_comparison_panel(self):
        src = _read("src/luzia_finance/ui/comparison_panel.py")
        assert "chat_input" not in src

    def test_no_chat_input_in_overview_panel(self):
        src = _read("src/luzia_finance/ui/overview_panel.py")
        assert "chat_input" not in src

    def test_no_chat_input_in_screener_panel(self):
        src = _read("src/luzia_finance/ui/screener_panel.py")
        assert "chat_input" not in src

    def test_no_chat_input_in_analysis_panel(self):
        src = _read("src/luzia_finance/ui/analysis_panel.py")
        assert "chat_input" not in src

    def test_input_appears_after_timeline(self):
        src = _read("pages/home.py")
        timeline_pos = src.find("for _idx, turn in enumerate(_chat_hist)")
        input_pos = src.find("user_input = st.chat_input")
        assert timeline_pos < input_pos, "El input debe aparecer despues del historial"

    def test_input_appears_after_suggested_questions(self):
        src = _read("pages/home.py")
        suggested_pos = src.find("cols_sugg = st.columns")
        input_pos = src.find("user_input = st.chat_input")
        assert suggested_pos < input_pos
