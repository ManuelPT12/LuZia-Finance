"""Tests del pipeline RAG: loader, chunker, indexer, retriever."""

import pytest

from luzia_finance.rag.chunker import chunk_document
from luzia_finance.rag.indexer import build_index
from luzia_finance.rag.loader import load_documents
from luzia_finance.rag.retriever import retrieve
from luzia_finance.rag.schema import Document, RetrievedFragment


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _write_doc(raw_dir, ticker, tipo, fecha, content):
    path = raw_dir / f"{ticker}__{tipo}__{fecha}.txt"
    path.write_text(content, encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def sample_raw_dir(tmp_path_factory):
    raw_dir = tmp_path_factory.mktemp("raw")
    _write_doc(
        raw_dir,
        "AAPL",
        "annual_report",
        "2023",
        "Apple Inc. es una empresa tecnologica conocida por el iPhone.\n\n"
        "La cadena de suministro de Apple depende de proveedores en Asia, principalmente TSMC en Taiwan.\n\n"
        "El segmento de Servicios de Apple, que incluye App Store y iCloud, genero ingresos record en 2023.\n\n"
        "Apple enfrenta riesgos regulatorios en la Union Europea relacionados con la App Store y el DMA.",
    )
    _write_doc(
        raw_dir,
        "MSFT",
        "annual_report",
        "2023",
        "Microsoft Azure es la segunda mayor plataforma de cloud computing del mundo.\n\n"
        "La integracion de inteligencia artificial en productos Microsoft como Copilot impulsa el crecimiento.\n\n"
        "Microsoft enfrenta competencia de Amazon Web Services y Google Cloud en el mercado cloud.",
    )
    return raw_dir


@pytest.fixture(scope="module")
def rag_index(tmp_path_factory, sample_raw_dir):
    docs = load_documents(sample_raw_dir)
    chunks = [c for doc in docs for c in chunk_document(doc)]
    index_dir = tmp_path_factory.mktemp("embeddings")
    build_index(chunks, index_dir)
    return index_dir


# ---------------------------------------------------------------------------
# loader
# ---------------------------------------------------------------------------


class TestLoader:
    def test_loads_expected_documents(self, sample_raw_dir):
        docs = load_documents(sample_raw_dir)
        assert len(docs) == 2

    def test_metadata_extracted_from_filename(self, sample_raw_dir):
        docs = load_documents(sample_raw_dir)
        aapl = next(d for d in docs if d.empresa == "AAPL")
        assert aapl.tipo_documento == "annual_report"
        assert aapl.fecha == "2023"
        assert aapl.fuente == "AAPL__annual_report__2023.txt"

    def test_ticker_uppercased(self, sample_raw_dir):
        docs = load_documents(sample_raw_dir)
        for doc in docs:
            assert doc.empresa == doc.empresa.upper()

    def test_invalid_filename_skipped(self, tmp_path):
        (tmp_path / "badname.txt").write_text("contenido", encoding="utf-8")
        docs = load_documents(tmp_path)
        assert docs == []

    def test_empty_dir_returns_empty(self, tmp_path):
        assert load_documents(tmp_path) == []


# ---------------------------------------------------------------------------
# chunker
# ---------------------------------------------------------------------------


class TestChunker:
    def test_produces_chunks(self):
        doc = Document(
            content="Parrafo uno.\n\nParrafo dos.\n\nParrafo tres.",
            empresa="TEST",
            fecha="2023",
            tipo_documento="report",
            fuente="test.txt",
        )
        chunks = chunk_document(doc)
        assert len(chunks) >= 1

    def test_chunk_preserves_metadata(self):
        doc = Document(
            content="Contenido de prueba para verificar metadatos del chunk.",
            empresa="AAPL",
            fecha="2023",
            tipo_documento="annual_report",
            fuente="AAPL__annual_report__2023.txt",
        )
        chunks = chunk_document(doc)
        assert all(c.empresa == "AAPL" for c in chunks)
        assert all(c.fecha == "2023" for c in chunks)
        assert all(c.fuente == "AAPL__annual_report__2023.txt" for c in chunks)

    def test_chunk_ids_are_unique(self):
        doc = Document(
            content="\n\n".join(
                f"Parrafo numero {i} con contenido relevante." for i in range(20)
            ),
            empresa="TEST",
            fecha="2023",
            tipo_documento="report",
            fuente="test.txt",
        )
        chunks = chunk_document(doc)
        ids = [c.chunk_id for c in chunks]
        assert len(ids) == len(set(ids))

    def test_all_content_covered(self):
        text = "Alfa beta gamma delta epsilon zeta eta theta iota kappa."
        doc = Document(
            content=text,
            empresa="TEST",
            fecha="2023",
            tipo_documento="report",
            fuente="test.txt",
        )
        chunks = chunk_document(doc)
        combined = " ".join(c.content for c in chunks)
        for word in text.split():
            assert word in combined

    def test_empty_document_returns_empty(self):
        doc = Document(
            content="",
            empresa="TEST",
            fecha="2023",
            tipo_documento="report",
            fuente="test.txt",
        )
        chunks = chunk_document(doc)
        assert chunks == []


# ---------------------------------------------------------------------------
# indexer + retriever (integration)
# ---------------------------------------------------------------------------


class TestRetriever:
    def test_retrieve_returns_fragments(self, rag_index):
        results = retrieve("riesgos de Apple", rag_index)
        assert len(results) > 0

    def test_fragments_have_required_fields(self, rag_index):
        results = retrieve("cloud computing", rag_index, top_k=3)
        for f in results:
            assert isinstance(f, RetrievedFragment)
            assert f.content
            assert f.fuente
            assert f.empresa
            assert f.fecha
            assert isinstance(f.score, float)

    def test_score_in_valid_range(self, rag_index):
        results = retrieve("tecnologia", rag_index)
        for f in results:
            assert 0.0 <= f.score <= 1.0, f"Score fuera de rango: {f.score}"

    def test_filter_by_empresa(self, rag_index):
        results = retrieve("ingresos y servicios", rag_index, empresa="AAPL", top_k=5)
        for f in results:
            assert f.empresa == "AAPL"

    def test_empresa_filter_fallback_when_no_match(self, rag_index):
        results = retrieve(
            "mercado financiero", rag_index, empresa="NONEXISTENT", top_k=3
        )
        assert isinstance(results, list)

    def test_empty_index_returns_empty(self, tmp_path):
        results = retrieve("cualquier consulta", tmp_path / "empty_index")
        assert results == []

    def test_top_k_respected(self, rag_index):
        results = retrieve("Apple Microsoft", rag_index, top_k=2)
        assert len(results) <= 2

    def test_relevant_fragment_for_apple_supply_chain(self, rag_index):
        results = retrieve(
            "cadena de suministro proveedores Asia", rag_index, empresa="AAPL"
        )
        assert len(results) > 0
        combined = " ".join(f.content.lower() for f in results)
        assert any(
            word in combined
            for word in ["cadena", "suministro", "proveedor", "tsmc", "asia"]
        )
