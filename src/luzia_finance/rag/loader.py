"""Carga documentos .txt desde data/raw/. Extrae metadatos del nombre de archivo.

Convencion de nombre: <TICKER>__<tipo_documento>__<fecha>.txt
Ejemplo: AAPL__annual_report__2023.txt
"""

import logging
from pathlib import Path

from luzia_finance.rag.schema import Document

logger = logging.getLogger(__name__)


def load_documents(raw_dir: Path) -> list[Document]:
    """Carga todos los .txt de raw_dir. Omite archivos con nombre invalido."""
    docs = []
    for path in sorted(raw_dir.glob("*.txt")):
        try:
            doc = _parse_file(path)
            docs.append(doc)
            logger.debug("Loaded: %s", path.name)
        except Exception as exc:
            logger.warning("Skipping %s: %s", path.name, exc)
    logger.info("Loaded %d documents from %s", len(docs), raw_dir)
    return docs


def _parse_file(path: Path) -> Document:
    parts = path.stem.split("__")
    if len(parts) != 3:
        raise ValueError(
            f"Nombre de archivo invalido '{path.name}'. "
            "Se espera: <TICKER>__<tipo_documento>__<fecha>.txt"
        )
    empresa, tipo_documento, fecha = parts[0].upper(), parts[1], parts[2]
    content = path.read_text(encoding="utf-8").strip()
    if not content:
        raise ValueError(f"El archivo '{path.name}' esta vacio.")
    return Document(
        content=content,
        empresa=empresa,
        fecha=fecha,
        tipo_documento=tipo_documento,
        fuente=path.name,
    )
