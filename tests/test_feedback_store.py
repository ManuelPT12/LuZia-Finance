"""Tests del almacen de feedback ampliado: set_vote, motivos, comentario y no duplicados."""

from luzia_finance.feedback.store import FeedbackStore


def _store(tmp_path):
    return FeedbackStore(db_path=tmp_path / "fb.db")


class TestSetVote:
    def test_set_vote_creates_row(self, tmp_path):
        s = _store(tmp_path)
        s.set_vote("turn_1", "dislike", reason="Faltaban fuentes.", comment="mejorar")
        rows = s.recent()
        assert len(rows) == 1
        assert rows[0].rating == "dislike"
        assert rows[0].reason == "Faltaban fuentes."
        assert rows[0].comment == "mejorar"
        assert rows[0].message_key == "turn_1"

    def test_no_duplicate_same_key(self, tmp_path):
        s = _store(tmp_path)
        s.set_vote("turn_1", "dislike", reason="poco clara")
        s.set_vote("turn_1", "dislike", reason="faltaban fuentes")
        rows = [r for r in s.recent() if r.message_key == "turn_1"]
        assert len(rows) == 1
        assert rows[0].reason == "faltaban fuentes"

    def test_vote_update_like_to_dislike(self, tmp_path):
        s = _store(tmp_path)
        s.set_vote("turn_2", "like")
        s.set_vote("turn_2", "dislike", reason="Otro motivo.")
        rows = [r for r in s.recent() if r.message_key == "turn_2"]
        assert len(rows) == 1
        assert rows[0].rating == "dislike"

    def test_distinct_keys_kept(self, tmp_path):
        s = _store(tmp_path)
        s.set_vote("turn_1", "like")
        s.set_vote("turn_2", "dislike")
        assert s.stats()["total"] == 2

    def test_comment_optional(self, tmp_path):
        s = _store(tmp_path)
        s.set_vote("turn_3", "dislike", reason="La respuesta era demasiado corta.")
        rows = [r for r in s.recent() if r.message_key == "turn_3"]
        assert rows[0].comment == ""

    def test_persistence_between_instances(self, tmp_path):
        s = _store(tmp_path)
        s.set_vote("turn_9", "like")
        s2 = FeedbackStore(db_path=tmp_path / "fb.db")
        assert any(r.message_key == "turn_9" for r in s2.recent())

    def test_stats_counts(self, tmp_path):
        s = _store(tmp_path)
        s.set_vote("a", "like")
        s.set_vote("b", "like")
        s.set_vote("c", "dislike")
        st = s.stats()
        assert st["likes"] == 2 and st["dislikes"] == 1 and st["total"] == 3
