"""Tests del feedback ligado a message_id (turno especifico)."""

from pathlib import Path


def _read(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


class TestFeedbackBinding:
    def test_feedback_key_uses_idx(self):
        src = _read("pages/home.py")
        assert "fb_up_{idx}" in src or 'f"fb_up_{idx}"' in src

    def test_feedback_key_is_turn_idx(self):
        src = _read("pages/home.py")
        assert 'msg_key = f"turn_{idx}"' in src

    def test_feedback_eligible_types_defined(self):
        src = _read("pages/home.py")
        assert "_FEEDBACK_ELIGIBLE" in src

    def test_feedback_only_on_assistant_messages(self):
        src = _read("pages/home.py")
        assert 'turn["role"] == "assistant" and msg_type in _FEEDBACK_ELIGIBLE' in src

    def test_dislike_form_key_unique_per_turn(self):
        src = _read("pages/home.py")
        assert 'key=f"fb_form_{idx}"' in src

    def test_vote_stored_by_turn_idx(self):
        src = _read("pages/home.py")
        assert "votes[idx]" in src

    def test_dislike_open_set_per_turn(self):
        src = _read("pages/home.py")
        assert "dislike_open" in src

    def test_feedback_widget_not_in_artifact_renderer(self):
        src = _read("src/luzia_finance/ui/artifact_renderer.py")
        assert "_render_feedback_widget" not in src
        assert "fb_up_" not in src

    def test_no_duplicate_feedback_in_same_turn(self):
        src = _read("pages/home.py")
        # El widget se define una vez y se llama una sola vez dentro del loop.
        import re

        calls = re.findall(r"(?<!def )_render_feedback_widget\(", src)
        assert len(calls) == 1, (
            f"Solo debe haber una llamada al widget, encontradas: {len(calls)}"
        )


class TestFeedbackPersistence:
    def test_record_feedback_uses_msg_key(self):
        src = _read("pages/home.py")
        assert "_record_feedback(msg_key" in src

    def test_feedback_votes_in_session_state(self):
        src = _read("pages/home.py")
        assert '"_feedback_votes"' in src or "_feedback_votes" in src

    def test_feedback_confirmation_shown(self):
        src = _read("pages/home.py")
        assert "Tu feedback se ha registrado" in src

    def test_feedback_store_call(self):
        src = _read("pages/home.py")
        assert "get_store" in src or "feedback.store" in src
