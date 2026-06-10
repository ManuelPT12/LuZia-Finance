"""Recupera fragmentos relevantes del indice ChromaDB dado una consulta."""

import logging
from pathlib import Path

import chromadb

from luzia_finance.rag.indexer import _EMBED_MODEL, COLLECTION_NAME
from luzia_finance.rag.schema import RetrievedFragment

logger = logging.getLogger(__name__)

_model = None


def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(_EMBED_MODEL)
    return _model


def _has_official_for_empresa(collection, empresa: str) -> bool:
    """True si hay al menos un chunk oficial indexado para esta empresa."""
    try:
        result = collection.get(
            where={
                "$and": [
                    {"empresa": {"$eq": empresa}},
                    {"source_type": {"$eq": "official"}},
                ]
            },
            limit=1,
            include=[],
        )
        return len(result.get("ids", [])) > 0
    except Exception:
        return False


def retrieve(
    query: str,
    index_dir: Path,
    empresa: str | None = None,
    top_k: int = 5,
) -> list[RetrievedFragment]:
    """Devuelve top_k fragmentos ordenados por relevancia. Lista vacia si no hay indice."""
    try:
        client = chromadb.PersistentClient(path=str(index_dir))
        collection = client.get_collection(COLLECTION_NAME)
    except Exception as exc:
        logger.info("Indice RAG no disponible (%s). Continuando sin evidencias.", exc)
        return []

    total = collection.count()
    if total == 0:
        return []

    model = _get_model()
    query_embedding = model.encode([query], show_progress_bar=False).tolist()

    where = None
    actual_k = min(top_k, total)

    if empresa:
        if _has_official_for_empresa(collection, empresa):
            where = {
                "$and": [
                    {"empresa": {"$eq": empresa}},
                    {"source_type": {"$eq": "official"}},
                ]
            }
            try:
                official_result = collection.get(where=where, include=[])
                official_count = len(official_result.get("ids", []))
                actual_k = min(top_k, official_count) if official_count > 0 else 0
            except Exception:
                actual_k = min(top_k, total)
        else:
            where = {"empresa": empresa}

    if actual_k == 0:
        return []

    try:
        results = collection.query(
            query_embeddings=query_embedding,
            n_results=actual_k,
            where=where,
            include=["documents", "metadatas", "distances"],
        )
    except Exception as exc:
        if empresa:
            logger.info(
                "Sin resultados para empresa=%s (%s). Consultando sin filtro.",
                empresa,
                exc,
            )
            return retrieve(query=query, index_dir=index_dir, empresa=None, top_k=top_k)
        logger.warning("Error en consulta RAG: %s", exc)
        return []

    fragments = []
    for doc, meta, dist, chunk_id in zip(
        results["documents"][0],
        results["metadatas"][0],
        results["distances"][0],
        results["ids"][0],
    ):
        score = round(max(0.0, 1.0 - dist), 4)
        st = meta.get("source_type", "synthetic")
        fragments.append(
            RetrievedFragment(
                content=doc,
                score=score,
                empresa=meta.get("empresa", ""),
                fecha=meta.get("fecha", ""),
                tipo_documento=meta.get("tipo_documento", ""),
                fuente=meta.get("fuente", ""),
                chunk_id=chunk_id,
                cik=meta.get("cik", ""),
                accession_number=meta.get("accession_number", ""),
                url_origen=meta.get("url_origen", ""),
                descargado_en=meta.get("descargado_en", ""),
                es_oficial=st == "official",
                section=meta.get("section", ""),
                source_type=st,
            )
        )

    logger.info(
        "RAG: %d fragmentos recuperados para consulta '%s...' (empresa=%s)",
        len(fragments),
        query[:40],
        empresa,
    )
    return fragments
