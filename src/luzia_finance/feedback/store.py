"""Almacen de feedback en SQLite local. Sin dependencias externas (stdlib).

El almacenamiento es local y reversible (un unico fichero .db). No expone datos
sensibles ni requiere credenciales. Pensado para la demo academica.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from luzia_finance.config import DATA_DIR
from luzia_finance.feedback.schema import FeedbackEntry

logger = logging.getLogger(__name__)

DEFAULT_DB_PATH = DATA_DIR / "feedback.db"

_VALID_RATINGS = ("like", "dislike")


class FeedbackStore:
    """Acceso a la tabla de feedback. Crea el esquema al instanciarse."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS feedback (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    rating TEXT NOT NULL,
                    message_type TEXT NOT NULL DEFAULT '',
                    message_excerpt TEXT NOT NULL DEFAULT '',
                    reason TEXT NOT NULL DEFAULT '',
                    comment TEXT NOT NULL DEFAULT '',
                    message_key TEXT NOT NULL DEFAULT ''
                )
                """
            )
            # Migracion suave para bases creadas antes de message_key.
            cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(feedback)").fetchall()
            }
            if "message_key" not in cols:
                conn.execute(
                    "ALTER TABLE feedback ADD COLUMN message_key "
                    "TEXT NOT NULL DEFAULT ''"
                )

    def add(
        self,
        rating: str,
        message_type: str = "",
        message_excerpt: str = "",
        reason: str = "",
        comment: str = "",
    ) -> int:
        if rating not in _VALID_RATINGS:
            raise ValueError(f"rating invalido: {rating}")
        created_at = datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO feedback "
                "(created_at, rating, message_type, message_excerpt, reason, comment) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    created_at,
                    rating,
                    message_type,
                    message_excerpt[:500],
                    reason,
                    comment[:1000],
                ),
            )
            return int(cur.lastrowid)

    def set_vote(
        self,
        message_key: str,
        rating: str,
        message_type: str = "",
        message_excerpt: str = "",
        reason: str = "",
        comment: str = "",
    ) -> int:
        """Registra o actualiza el voto de un mensaje concreto (sin duplicados).

        Si ya existe feedback para ese `message_key`, se reemplaza (permite cambiar
        de voto o anadir motivo/comentario). Devuelve el id de la fila resultante.
        """
        if rating not in _VALID_RATINGS:
            raise ValueError(f"rating invalido: {rating}")
        if not message_key:
            return self.add(rating, message_type, message_excerpt, reason, comment)
        created_at = datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._connect() as conn:
            conn.execute("DELETE FROM feedback WHERE message_key = ?", (message_key,))
            cur = conn.execute(
                "INSERT INTO feedback "
                "(created_at, rating, message_type, message_excerpt, reason, "
                "comment, message_key) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    created_at,
                    rating,
                    message_type,
                    message_excerpt[:500],
                    reason,
                    comment[:1000],
                    message_key,
                ),
            )
            return int(cur.lastrowid)

    def stats(self) -> dict[str, int]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT rating, COUNT(*) AS n FROM feedback GROUP BY rating"
            ).fetchall()
        counts = {r["rating"]: r["n"] for r in rows}
        likes = counts.get("like", 0)
        dislikes = counts.get("dislike", 0)
        return {"likes": likes, "dislikes": dislikes, "total": likes + dislikes}

    def recent(self, limit: int = 20) -> list[FeedbackEntry]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM feedback ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [
            FeedbackEntry(
                id=r["id"],
                created_at=r["created_at"],
                rating=r["rating"],
                message_type=r["message_type"],
                message_excerpt=r["message_excerpt"],
                reason=r["reason"],
                comment=r["comment"],
                message_key=r["message_key"] if "message_key" in r.keys() else "",
            )
            for r in rows
        ]


_DEFAULT_STORE: FeedbackStore | None = None


def get_store() -> FeedbackStore:
    """Devuelve el almacen por defecto (singleton perezoso)."""
    global _DEFAULT_STORE
    if _DEFAULT_STORE is None:
        _DEFAULT_STORE = FeedbackStore()
    return _DEFAULT_STORE
