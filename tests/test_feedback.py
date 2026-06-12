"""Tests del almacen de feedback en SQLite (Etapa 9)."""

import pytest

from luzia_finance.feedback.store import FeedbackStore


@pytest.fixture
def store(tmp_path):
    return FeedbackStore(tmp_path / "fb.db")


class TestStore:
    def test_add_like(self, store):
        fid = store.add("like", message_type="screener", message_excerpt="Ranking")
        assert fid > 0

    def test_invalid_rating(self, store):
        with pytest.raises(ValueError):
            store.add("meh")

    def test_stats(self, store):
        store.add("like")
        store.add("like")
        store.add("dislike", reason="impreciso")
        s = store.stats()
        assert s["likes"] == 2
        assert s["dislikes"] == 1
        assert s["total"] == 3

    def test_recent_order(self, store):
        store.add("like", message_excerpt="primero")
        store.add("dislike", message_excerpt="segundo")
        recent = store.recent()
        assert recent[0].message_excerpt == "segundo"
        assert recent[1].message_excerpt == "primero"

    def test_reason_and_comment_persisted(self, store):
        store.add("dislike", reason="dato erroneo", comment="el VaR no cuadra")
        e = store.recent(1)[0]
        assert e.reason == "dato erroneo"
        assert e.comment == "el VaR no cuadra"

    def test_excerpt_truncated(self, store):
        store.add("like", message_excerpt="x" * 1000)
        e = store.recent(1)[0]
        assert len(e.message_excerpt) <= 500

    def test_persistence_across_instances(self, tmp_path):
        path = tmp_path / "fb.db"
        s1 = FeedbackStore(path)
        s1.add("like")
        s2 = FeedbackStore(path)
        assert s2.stats()["likes"] == 1
