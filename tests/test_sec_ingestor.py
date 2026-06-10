"""Tests del ingestor SEC EDGAR."""

import json
from datetime import datetime, timedelta, timezone
from unittest.mock import patch


class TestSecIngestGating:
    def test_skipped_when_use_sec_edgar_false(self):
        with patch("luzia_finance.sec_edgar.ingestor.USE_SEC_EDGAR", False):
            from luzia_finance.sec_edgar.ingestor import sec_ingest

            result = sec_ingest("AAPL")
        assert result == "skipped"

    def test_skipped_when_no_user_agent(self):
        with (
            patch("luzia_finance.sec_edgar.ingestor.USE_SEC_EDGAR", True),
            patch("luzia_finance.sec_edgar.ingestor.SEC_USER_AGENT", ""),
        ):
            from luzia_finance.sec_edgar.ingestor import sec_ingest

            result = sec_ingest("AAPL")
        assert result == "skipped"

    def test_skipped_when_cik_not_found(self):
        with (
            patch("luzia_finance.sec_edgar.ingestor.USE_SEC_EDGAR", True),
            patch(
                "luzia_finance.sec_edgar.ingestor.SEC_USER_AGENT", "test test@test.com"
            ),
            patch("luzia_finance.sec_edgar.ingestor.lookup_cik", return_value=None),
        ):
            from luzia_finance.sec_edgar.ingestor import sec_ingest

            result = sec_ingest("BBVA")
        assert result == "skipped"

    def test_failed_on_unrecoverable_exception(self):
        with (
            patch("luzia_finance.sec_edgar.ingestor.USE_SEC_EDGAR", True),
            patch(
                "luzia_finance.sec_edgar.ingestor.SEC_USER_AGENT", "test test@test.com"
            ),
            patch(
                "luzia_finance.sec_edgar.ingestor.lookup_cik", return_value="0000320193"
            ),
            patch(
                "luzia_finance.sec_edgar.ingestor._do_ingest",
                side_effect=RuntimeError("boom"),
            ),
        ):
            from luzia_finance.sec_edgar.ingestor import sec_ingest

            result = sec_ingest("AAPL")
        assert result == "failed"


class TestIsFresh:
    def test_is_fresh_true_when_recent(self):
        from luzia_finance.sec_edgar.ingestor import _is_fresh

        recent = datetime.now(timezone.utc).isoformat()
        assert _is_fresh(recent, ttl_days=30)

    def test_is_fresh_false_when_old(self):
        from luzia_finance.sec_edgar.ingestor import _is_fresh

        old = (datetime.now(timezone.utc) - timedelta(days=35)).isoformat()
        assert not _is_fresh(old, ttl_days=30)

    def test_is_fresh_false_on_invalid_date(self):
        from luzia_finance.sec_edgar.ingestor import _is_fresh

        assert not _is_fresh("not-a-date", ttl_days=30)

    def test_is_fresh_boundary_at_ttl(self):
        from luzia_finance.sec_edgar.ingestor import _is_fresh

        exactly_ttl = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
        # 30 days old with ttl=30 → NOT fresh (age=30, not < 30)
        assert not _is_fresh(exactly_ttl, ttl_days=30)


class TestFindLatestCached:
    def test_returns_none_when_no_cache(self, tmp_path):
        with patch("luzia_finance.sec_edgar.ingestor.SEC_CACHE_DIR", tmp_path):
            from luzia_finance.sec_edgar.ingestor import _find_latest_cached

            result = _find_latest_cached("0000320193")
        assert result is None

    def test_returns_most_recent_filing(self, tmp_path):
        cik = "0000320193"
        filings_dir = tmp_path / "filings" / cik
        old_dir = filings_dir / "00001"
        new_dir = filings_dir / "00002"
        old_dir.mkdir(parents=True)
        new_dir.mkdir(parents=True)

        old_meta = {
            "filed": "2023-11-01",
            "downloaded_at": datetime.now(timezone.utc).isoformat(),
        }
        new_meta = {
            "filed": "2024-11-01",
            "downloaded_at": datetime.now(timezone.utc).isoformat(),
        }
        (old_dir / "metadata.json").write_text(json.dumps(old_meta), encoding="utf-8")
        (new_dir / "metadata.json").write_text(json.dumps(new_meta), encoding="utf-8")

        with patch("luzia_finance.sec_edgar.ingestor.SEC_CACHE_DIR", tmp_path):
            from luzia_finance.sec_edgar.ingestor import _find_latest_cached

            result = _find_latest_cached(cik)

        assert result is not None
        path, meta = result
        assert meta["filed"] == "2024-11-01"


class TestBuildDocuments:
    def test_uses_ticker_as_empresa(self):
        from luzia_finance.sec_edgar.filings import FilingInfo
        from luzia_finance.sec_edgar.ingestor import _build_documents

        filing = FilingInfo(
            cik="0000320193",
            company_name="Apple Inc.",
            form="10-K",
            filed="2024-11-01",
            accession_number="0000320193-24-000123",
            primary_document="aapl-20240928.htm",
            document_url="https://www.sec.gov/Archives/...",
        )
        sections = {"Item 1": "Business description here.", "Item 1A": "Risk factors."}
        docs = _build_documents("AAPL", filing, sections, "2025-01-01T00:00:00+00:00")

        for doc in docs:
            assert doc.empresa == "AAPL"
            assert doc.empresa != "Apple Inc."

    def test_sets_source_type_official(self):
        from luzia_finance.sec_edgar.filings import FilingInfo
        from luzia_finance.sec_edgar.ingestor import _build_documents

        filing = FilingInfo(
            cik="0000320193",
            company_name="Apple Inc.",
            form="10-K",
            filed="2024-11-01",
            accession_number="0000320193-24-000123",
            primary_document="aapl-20240928.htm",
            document_url="https://www.sec.gov/Archives/...",
        )
        docs = _build_documents(
            "AAPL", filing, {"Full Document": "text"}, "2025-01-01T00:00:00+00:00"
        )

        for doc in docs:
            assert doc.source_type == "official"
            assert doc.es_oficial is True

    def test_sets_section_name(self):
        from luzia_finance.sec_edgar.filings import FilingInfo
        from luzia_finance.sec_edgar.ingestor import _build_documents

        filing = FilingInfo(
            cik="0000320193",
            company_name="Apple Inc.",
            form="10-K",
            filed="2024-11-01",
            accession_number="0000320193-24-000123",
            primary_document="aapl-20240928.htm",
            document_url="https://www.sec.gov/Archives/...",
        )
        docs = _build_documents(
            "AAPL", filing, {"Item 1A": "Risk text."}, "2025-01-01T00:00:00+00:00"
        )

        assert len(docs) == 1
        assert docs[0].section == "Item 1A"

    def test_fuente_includes_ticker_and_section(self):
        from luzia_finance.sec_edgar.filings import FilingInfo
        from luzia_finance.sec_edgar.ingestor import _build_documents

        filing = FilingInfo(
            cik="0000320193",
            company_name="Apple Inc.",
            form="10-K",
            filed="2024-11-01",
            accession_number="0000320193-24-000123",
            primary_document="aapl-20240928.htm",
            document_url="https://www.sec.gov/Archives/...",
        )
        docs = _build_documents(
            "AAPL", filing, {"Item 7": "MD&A text."}, "2025-01-01T00:00:00+00:00"
        )

        assert "AAPL" in docs[0].fuente
        assert "item_7" in docs[0].fuente


class TestDownloadAndIndex:
    def test_returns_official_on_successful_download(self, tmp_path):
        from unittest.mock import MagicMock

        from luzia_finance.sec_edgar.filings import FilingInfo

        mock_filing = FilingInfo(
            cik="0000320193",
            company_name="Apple Inc.",
            form="10-K",
            filed="2024-11-01",
            accession_number="0000320193-24-000123",
            primary_document="aapl-20240928.htm",
            document_url="https://www.sec.gov/Archives/data/320193/000032019324000123/aapl-20240928.htm",
        )
        mock_resp = MagicMock()
        mock_resp.text = "<html><body><p>Item 1. Business text here.</p></body></html>"

        with (
            patch(
                "luzia_finance.sec_edgar.ingestor.get_latest_filing",
                return_value=mock_filing,
            ),
            patch("luzia_finance.sec_edgar.ingestor.get", return_value=mock_resp),
            patch("luzia_finance.sec_edgar.ingestor.upsert_chunks"),
            patch("luzia_finance.sec_edgar.ingestor.SEC_CACHE_DIR", tmp_path),
            patch(
                "luzia_finance.sec_edgar.ingestor.EMBEDDINGS_DIR",
                tmp_path / "embeddings",
            ),
            patch("luzia_finance.sec_edgar.ingestor.SEC_FORMS", ["10-K"]),
        ):
            from luzia_finance.sec_edgar.ingestor import _download_and_index

            result = _download_and_index("AAPL", "0000320193", on_step=None)

        assert result == "official"

    def test_returns_failed_when_download_error(self, tmp_path):
        from luzia_finance.sec_edgar.client import SECClientError
        from luzia_finance.sec_edgar.filings import FilingInfo

        mock_filing = FilingInfo(
            cik="0000320193",
            company_name="Apple Inc.",
            form="10-K",
            filed="2024-11-01",
            accession_number="0000320193-24-000123",
            primary_document="aapl-20240928.htm",
            document_url="https://www.sec.gov/Archives/...",
        )

        with (
            patch(
                "luzia_finance.sec_edgar.ingestor.get_latest_filing",
                return_value=mock_filing,
            ),
            patch(
                "luzia_finance.sec_edgar.ingestor.get",
                side_effect=SECClientError("network down"),
            ),
            patch("luzia_finance.sec_edgar.ingestor.SEC_CACHE_DIR", tmp_path),
            patch("luzia_finance.sec_edgar.ingestor.SEC_FORMS", ["10-K"]),
        ):
            from luzia_finance.sec_edgar.ingestor import _download_and_index

            result = _download_and_index("AAPL", "0000320193", on_step=None)

        assert result == "failed"
