from dataclasses import dataclass


@dataclass
class Document:
    content: str
    empresa: str
    fecha: str
    tipo_documento: str
    fuente: str
    cik: str = ""
    accession_number: str = ""
    url_origen: str = ""
    descargado_en: str = ""
    es_oficial: bool = False
    section: str = ""
    source_type: str = "synthetic"


@dataclass
class Chunk:
    content: str
    chunk_id: str
    empresa: str
    fecha: str
    tipo_documento: str
    fuente: str
    cik: str = ""
    accession_number: str = ""
    url_origen: str = ""
    descargado_en: str = ""
    es_oficial: bool = False
    section: str = ""
    source_type: str = "synthetic"


@dataclass
class RetrievedFragment:
    content: str
    score: float
    empresa: str
    fecha: str
    tipo_documento: str
    fuente: str
    chunk_id: str
    cik: str = ""
    accession_number: str = ""
    url_origen: str = ""
    descargado_en: str = ""
    es_oficial: bool = False
    section: str = ""
    source_type: str = "synthetic"
