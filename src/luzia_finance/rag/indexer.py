"""Construye el indice vectorial ChromaDB a partir de chunks pre-computados."""

import logging
from pathlib import Path

import chromadb

from luzia_finance.rag.schema import Chunk

logger = logging.getLogger(__name__)

COLLECTION_NAME = "luzia_docs"
_EMBED_MODEL = "all-MiniLM-L6-v2"
_BATCH_SIZE = 64


def _get_embedding_fn():
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(_EMBED_MODEL)

    def embed(texts: list[str]) -> list[list[float]]:
        return model.encode(texts, show_progress_bar=False).tolist()

    return embed


def _chunk_to_metadata(c: Chunk) -> dict:
    return {
        "empresa": c.empresa,
        "fecha": c.fecha,
        "tipo_documento": c.tipo_documento,
        "fuente": c.fuente,
        "source_type": c.source_type,
        "cik": c.cik,
        "accession_number": c.accession_number,
        "section": c.section,
        "url_origen": c.url_origen,
        "descargado_en": c.descargado_en,
    }


def build_index(chunks: list[Chunk], index_dir: Path) -> None:
    """Reconstruye el indice completo en index_dir desde cero."""
    if not chunks:
        logger.warning("No hay chunks para indexar.")
        return

    index_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(index_dir))

    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass

    collection = client.create_collection(
        COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    embed = _get_embedding_fn()

    for i in range(0, len(chunks), _BATCH_SIZE):
        batch = chunks[i : i + _BATCH_SIZE]
        texts = [c.content for c in batch]
        embeddings = embed(texts)
        collection.add(
            documents=texts,
            embeddings=embeddings,
            metadatas=[_chunk_to_metadata(c) for c in batch],
            ids=[c.chunk_id for c in batch],
        )
        logger.debug("Indexed batch %d-%d", i, i + len(batch))

    logger.info("Index built: %d chunks in %s", len(chunks), index_dir)


def upsert_chunks(chunks: list[Chunk], index_dir: Path) -> None:
    """Inserta o actualiza chunks en el indice sin destruirlo."""
    if not chunks:
        return

    index_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(index_dir))
    collection = client.get_or_create_collection(
        COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    embed = _get_embedding_fn()

    for i in range(0, len(chunks), _BATCH_SIZE):
        batch = chunks[i : i + _BATCH_SIZE]
        texts = [c.content for c in batch]
        embeddings = embed(texts)
        collection.upsert(
            documents=texts,
            embeddings=embeddings,
            metadatas=[_chunk_to_metadata(c) for c in batch],
            ids=[c.chunk_id for c in batch],
        )
        logger.debug("Upserted batch %d-%d", i, i + len(batch))

    logger.info("Upserted %d chunks in %s", len(chunks), index_dir)
