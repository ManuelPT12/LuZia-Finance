"""Script para construir el indice RAG desde data/raw/.

Uso:
    python -m luzia_finance.rag.build_index
"""

import logging
import sys

from luzia_finance.config import EMBEDDINGS_DIR, RAW_DIR
from luzia_finance.rag.chunker import chunk_document
from luzia_finance.rag.indexer import build_index
from luzia_finance.rag.loader import load_documents
from luzia_finance.utils.logging import setup_logging


def main() -> None:
    setup_logging()
    logger = logging.getLogger(__name__)

    docs = load_documents(RAW_DIR)
    if not docs:
        logger.error("No se encontraron documentos en %s", RAW_DIR)
        sys.exit(1)

    chunks = [chunk for doc in docs for chunk in chunk_document(doc)]
    logger.info("Total chunks: %d desde %d documentos", len(chunks), len(docs))

    build_index(chunks, EMBEDDINGS_DIR)
    logger.info("Indice RAG listo en %s", EMBEDDINGS_DIR)


if __name__ == "__main__":
    main()
