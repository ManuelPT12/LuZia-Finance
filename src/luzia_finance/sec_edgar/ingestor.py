"""Descarga, extrae e indexa informes 10-K de SEC EDGAR bajo demanda."""

import json
import logging
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from luzia_finance.config import (
    EMBEDDINGS_DIR,
    SEC_CACHE_DIR,
    SEC_CACHE_TTL_DAYS,
    SEC_FORMS,
    SEC_MAX_CHUNKS_PER_FILING,
    SEC_USER_AGENT,
    USE_SEC_EDGAR,
)
from luzia_finance.rag.chunker import chunk_document
from luzia_finance.rag.indexer import upsert_chunks
from luzia_finance.rag.schema import Document
from luzia_finance.sec_edgar.catalog import lookup_cik
from luzia_finance.sec_edgar.client import SECClientError, get
from luzia_finance.sec_edgar.extractor import extract_sections
from luzia_finance.sec_edgar.filings import FilingInfo, get_latest_filing

logger = logging.getLogger(__name__)

_MSG_DOWNLOAD = "Descargando ultimo informe anual 10-K..."
_MSG_EXTRACT = "Extrayendo secciones relevantes..."
_MSG_EMBED = "Generando embeddings..."
_MSG_INDEX = "Indexando evidencias oficiales..."
_MSG_CACHED = "Reutilizando documentacion oficial SEC EDGAR cacheada..."
_MSG_SKIP = (
    "SEC no disponible. Continuando con analisis cuantitativo y fallback documental..."
)


def _step(on_step: Callable[[str], None] | None, msg: str) -> None:
    logger.info(msg)
    if on_step:
        on_step(msg)


def _is_fresh(iso_str: str, ttl_days: int) -> bool:
    try:
        dt = datetime.fromisoformat(iso_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return (datetime.now(timezone.utc) - dt).days < ttl_days
    except Exception:
        return False


def _load_metadata(cache_path: Path) -> dict | None:
    meta_file = cache_path / "metadata.json"
    if not meta_file.exists():
        return None
    try:
        return json.loads(meta_file.read_text(encoding="utf-8"))
    except Exception:
        return None


def _save_metadata(cache_path: Path, metadata: dict) -> None:
    cache_path.mkdir(parents=True, exist_ok=True)
    (cache_path / "metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def _find_latest_cached(cik: str) -> tuple[Path, dict] | None:
    """Devuelve (cache_path, metadata) del filing mas reciente cacheado, o None."""
    base = SEC_CACHE_DIR / "filings" / cik
    if not base.exists():
        return None
    best_date = ""
    best_path: Path | None = None
    best_meta: dict | None = None
    for subdir in base.iterdir():
        if not subdir.is_dir():
            continue
        meta = _load_metadata(subdir)
        if meta and meta.get("filed", "") > best_date:
            best_date = meta["filed"]
            best_path = subdir
            best_meta = meta
    if best_path and best_meta:
        return best_path, best_meta
    return None


def _build_documents(
    ticker: str, filing: FilingInfo, sections: dict[str, str], downloaded_at: str
) -> list[Document]:
    docs = []
    for section_name, content in sections.items():
        slug = section_name.lower().replace(" ", "_")
        fuente = f"{ticker}__{filing.form}__{filing.filed}__{slug}"
        docs.append(
            Document(
                content=content,
                empresa=ticker,
                fecha=filing.filed,
                tipo_documento=filing.form,
                fuente=fuente,
                cik=filing.cik,
                accession_number=filing.accession_number,
                url_origen=filing.document_url,
                descargado_en=downloaded_at,
                es_oficial=True,
                section=section_name,
                source_type="official",
            )
        )
    return docs


def _index_sections(
    ticker: str,
    filing: FilingInfo,
    sections: dict[str, str],
    meta: dict,
    cache_path: Path,
    on_step: Callable[[str], None] | None,
) -> None:
    downloaded_at = meta.get("downloaded_at", datetime.now(timezone.utc).isoformat())
    docs = _build_documents(ticker, filing, sections, downloaded_at)

    all_chunks = []
    for doc in docs:
        all_chunks.extend(chunk_document(doc))

    if len(all_chunks) > SEC_MAX_CHUNKS_PER_FILING:
        logger.warning(
            "Truncando %d chunks a %d para %s.",
            len(all_chunks),
            SEC_MAX_CHUNKS_PER_FILING,
            ticker,
        )
        all_chunks = all_chunks[:SEC_MAX_CHUNKS_PER_FILING]

    _step(on_step, _MSG_EMBED)
    _step(on_step, _MSG_INDEX)
    upsert_chunks(all_chunks, EMBEDDINGS_DIR)

    meta["indexed_at"] = datetime.now(timezone.utc).isoformat()
    _save_metadata(cache_path, meta)
    logger.info("Indexados %d chunks oficiales para %s.", len(all_chunks), ticker)


def _index_from_cache(
    ticker: str,
    cache_path: Path,
    meta: dict,
    on_step: Callable[[str], None] | None,
) -> str:
    sections_file = cache_path / "sections.json"
    text_file = cache_path / "text.txt"

    if sections_file.exists():
        sections = json.loads(sections_file.read_text(encoding="utf-8"))
    elif text_file.exists():
        sections = {"Full Document": text_file.read_text(encoding="utf-8")}
    else:
        return "failed"

    filing = FilingInfo(
        cik=meta.get("cik", ""),
        company_name=meta.get("company_name", ticker),
        form=meta.get("form", "10-K"),
        filed=meta.get("filed", ""),
        accession_number=meta.get("accession_number", ""),
        primary_document=meta.get("primary_document", ""),
        document_url=meta.get("document_url", ""),
    )
    _index_sections(ticker, filing, sections, meta, cache_path, on_step)
    return "cached"


def _download_and_index(
    ticker: str,
    cik: str,
    on_step: Callable[[str], None] | None,
) -> str:
    form = SEC_FORMS[0] if SEC_FORMS else "10-K"
    filing = get_latest_filing(cik_padded=cik, form=form)
    if not filing:
        logger.info("No hay %s disponible para %s (CIK %s).", form, ticker, cik)
        return "skipped"

    _step(on_step, _MSG_DOWNLOAD)
    try:
        resp = get(filing.document_url)
        html = resp.text
    except SECClientError as exc:
        logger.warning("No se pudo descargar el 10-K de %s: %s", ticker, exc)
        _step(on_step, _MSG_SKIP)
        return "failed"

    _step(on_step, _MSG_EXTRACT)
    sections = extract_sections(html)

    now_iso = datetime.now(timezone.utc).isoformat()
    acc_nodashes = filing.accession_number.replace("-", "")
    cache_path = SEC_CACHE_DIR / "filings" / cik / acc_nodashes
    cache_path.mkdir(parents=True, exist_ok=True)

    (cache_path / "text.txt").write_text(
        "\n\n".join(sections.values()), encoding="utf-8"
    )
    (cache_path / "sections.json").write_text(
        json.dumps(sections, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    meta: dict = {
        "cik": filing.cik,
        "company_name": filing.company_name,
        "ticker": ticker,
        "form": filing.form,
        "filed": filing.filed,
        "accession_number": filing.accession_number,
        "primary_document": filing.primary_document,
        "document_url": filing.document_url,
        "downloaded_at": now_iso,
    }
    _save_metadata(cache_path, meta)

    _index_sections(ticker, filing, sections, meta, cache_path, on_step)
    return "official"


def _do_ingest(ticker: str, cik: str, on_step: Callable[[str], None] | None) -> str:
    cached = _find_latest_cached(cik)

    if cached:
        cache_path, meta = cached
        indexed_at = meta.get("indexed_at", "")
        if indexed_at and _is_fresh(indexed_at, SEC_CACHE_TTL_DAYS):
            _step(on_step, _MSG_CACHED)
            return "cached"

        # Download is cached but index is stale or missing
        downloaded_at = meta.get("downloaded_at", "")
        text_file = cache_path / "text.txt"
        if (
            text_file.exists()
            and downloaded_at
            and _is_fresh(downloaded_at, SEC_CACHE_TTL_DAYS)
        ):
            _step(on_step, _MSG_CACHED)
            return _index_from_cache(ticker, cache_path, meta, on_step)

    return _download_and_index(ticker, cik, on_step)


def sec_ingest(
    ticker: str,
    on_step: Callable[[str], None] | None = None,
) -> str:
    """
    Descarga e indexa el ultimo 10-K del ticker si USE_SEC_EDGAR=true.

    Returns:
        "official"  — descargado e indexado por primera vez
        "cached"    — reutilizado desde cache local
        "skipped"   — ticker no-US o SEC EDGAR deshabilitado
        "failed"    — error no recuperable
    """
    if not USE_SEC_EDGAR:
        return "skipped"

    if not SEC_USER_AGENT:
        logger.warning(
            "SEC_USER_AGENT no configurado. Saltando ingestión SEC EDGAR. "
            "Configura SEC_USER_AGENT en .env (ej: 'Nombre email@ejemplo.com')."
        )
        return "skipped"

    cik = lookup_cik(ticker)
    if not cik:
        logger.info(
            "Ticker %s no encontrado en el catalogo SEC (posiblemente no-US). Saltando.",
            ticker,
        )
        return "skipped"

    try:
        return _do_ingest(ticker=ticker, cik=cik, on_step=on_step)
    except Exception as exc:
        logger.error("Error en ingestión SEC EDGAR para %s: %s", ticker, exc)
        _step(on_step, _MSG_SKIP)
        return "failed"
