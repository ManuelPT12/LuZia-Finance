"""Catalogo de tickers SEC: traduce ticker -> CIK (10 digitos)."""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import requests

from luzia_finance.config import SEC_CACHE_DIR, SEC_CATALOG_TTL_DAYS, SEC_USER_AGENT

logger = logging.getLogger(__name__)

_CATALOG_URL = "https://www.sec.gov/files/company_tickers.json"
_CATALOG_FILE: Path = SEC_CACHE_DIR / "catalog.json"
_CATALOG_META: Path = SEC_CACHE_DIR / "catalog_meta.json"


def _catalog_is_fresh() -> bool:
    if not _CATALOG_FILE.exists() or not _CATALOG_META.exists():
        return False
    try:
        meta = json.loads(_CATALOG_META.read_text(encoding="utf-8"))
        downloaded_at = datetime.fromisoformat(meta["downloaded_at"])
        age_days = (datetime.now(timezone.utc) - downloaded_at).days
        return age_days < SEC_CATALOG_TTL_DAYS
    except Exception:
        return False


def _download_catalog() -> None:
    SEC_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": SEC_USER_AGENT}
    resp = requests.get(_CATALOG_URL, headers=headers, timeout=30)
    resp.raise_for_status()
    _CATALOG_FILE.write_text(resp.text, encoding="utf-8")
    _CATALOG_META.write_text(
        json.dumps({"downloaded_at": datetime.now(timezone.utc).isoformat()}),
        encoding="utf-8",
    )
    logger.info("Catalogo SEC descargado: %d entradas", len(json.loads(resp.text)))


def lookup_cik(ticker: str) -> str | None:
    """Devuelve CIK de 10 digitos para el ticker dado, o None si no se encuentra."""
    ticker_upper = ticker.upper()

    if not _catalog_is_fresh():
        try:
            _download_catalog()
        except Exception as exc:
            logger.warning("No se pudo descargar el catalogo SEC: %s", exc)
            if not _CATALOG_FILE.exists():
                return None

    try:
        catalog = json.loads(_CATALOG_FILE.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.warning("Error leyendo catalogo SEC: %s", exc)
        return None

    for entry in catalog.values():
        if str(entry.get("ticker", "")).upper() == ticker_upper:
            cik_raw = entry.get("cik_str") or entry.get("cik")
            if cik_raw is not None:
                return f"{int(cik_raw):010d}"
    return None
