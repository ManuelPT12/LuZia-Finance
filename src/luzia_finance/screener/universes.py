"""Carga de universos educativos estaticos desde JSON local versionado."""

from __future__ import annotations

import json
import logging
from functools import lru_cache

from luzia_finance.config import UNIVERSES_DIR
from luzia_finance.screener.schema import Universe

logger = logging.getLogger(__name__)

KNOWN_UNIVERSES = (
    "technology_demo",
    "sp500_sample",
    "nasdaq_sample",
    "ibex35_sample",
    "commodities_demo",
    "index_funds_demo",
)


class UniverseError(Exception):
    pass


def _dedup_preserve(tickers: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for t in tickers:
        u = t.strip().upper()
        if u and u not in seen:
            seen.add(u)
            out.append(u)
    return out


@lru_cache(maxsize=8)
def load_universe(universe_id: str) -> Universe:
    """Carga un universo por id. Lanza UniverseError si no existe o es invalido."""
    path = UNIVERSES_DIR / f"{universe_id}.json"
    if not path.exists():
        raise UniverseError(f"Universo no encontrado: {universe_id}")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise UniverseError(f"Universo {universe_id} con JSON invalido: {exc}") from exc

    for field_name in (
        "id",
        "name",
        "description",
        "tickers",
        "updated_at",
        "limitation",
    ):
        if field_name not in raw:
            raise UniverseError(
                f"Universo {universe_id} sin campo obligatorio: {field_name}"
            )

    tickers = _dedup_preserve(list(raw["tickers"]))
    if not tickers:
        raise UniverseError(f"Universo {universe_id} sin tickers validos.")

    return Universe(
        id=raw["id"],
        name=raw["name"],
        description=raw["description"],
        tickers=tickers,
        updated_at=raw["updated_at"],
        limitation=raw["limitation"],
    )


def available_universes() -> list[str]:
    """Lista los ids de universos disponibles en disco."""
    if not UNIVERSES_DIR.exists():
        return []
    return sorted(p.stem for p in UNIVERSES_DIR.glob("*.json"))
