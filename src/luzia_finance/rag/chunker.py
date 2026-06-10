"""Chunking por parrafos con limite de tamano. Preserva metadatos del documento."""

import logging

from luzia_finance.rag.schema import Chunk, Document

logger = logging.getLogger(__name__)

_DEFAULT_CHUNK_SIZE = 800
_HARD_SPLIT_SIZE = 1200


def chunk_document(
    doc: Document,
    chunk_size: int = _DEFAULT_CHUNK_SIZE,
) -> list[Chunk]:
    """Divide un documento en chunks por parrafos acumulados hasta chunk_size caracteres."""
    paragraphs = [p.strip() for p in doc.content.split("\n\n") if p.strip()]
    chunks: list[Chunk] = []
    current: list[str] = []
    current_len = 0
    idx = 0

    def flush() -> None:
        nonlocal idx, current, current_len
        if current:
            chunks.append(_make_chunk(doc, "\n\n".join(current), idx))
            idx += 1
            current = []
            current_len = 0

    for para in paragraphs:
        para_len = len(para)

        if para_len > _HARD_SPLIT_SIZE:
            flush()
            for sub in _split_by_chars(para, _HARD_SPLIT_SIZE):
                chunks.append(_make_chunk(doc, sub, idx))
                idx += 1
            continue

        if current_len + para_len > chunk_size and current:
            flush()

        current.append(para)
        current_len += para_len + 2

    flush()
    logger.debug("Chunked '%s' into %d chunks", doc.fuente, len(chunks))
    return chunks


def _make_chunk(doc: Document, content: str, idx: int) -> Chunk:
    return Chunk(
        content=content,
        chunk_id=f"{doc.fuente}__chunk_{idx:04d}",
        empresa=doc.empresa,
        fecha=doc.fecha,
        tipo_documento=doc.tipo_documento,
        fuente=doc.fuente,
        cik=doc.cik,
        accession_number=doc.accession_number,
        url_origen=doc.url_origen,
        descargado_en=doc.descargado_en,
        es_oficial=doc.es_oficial,
        section=doc.section,
        source_type=doc.source_type,
    )


def _split_by_chars(text: str, size: int) -> list[str]:
    parts = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        parts.append(text[start:end].strip())
        start = end
    return [p for p in parts if p]
