"""Tests del catalogo SEC EDGAR."""

import json
from datetime import datetime, timedelta, timezone
from unittest.mock import patch


class TestCatalogFreshness:
    def test_catalog_not_fresh_when_no_files(self, tmp_path):
        with (
            patch(
                "luzia_finance.sec_edgar.catalog._CATALOG_FILE",
                tmp_path / "catalog.json",
            ),
            patch(
                "luzia_finance.sec_edgar.catalog._CATALOG_META",
                tmp_path / "catalog_meta.json",
            ),
        ):
            from luzia_finance.sec_edgar.catalog import _catalog_is_fresh

            assert not _catalog_is_fresh()

    def test_catalog_not_fresh_when_expired(self, tmp_path):
        meta_file = tmp_path / "catalog_meta.json"
        catalog_file = tmp_path / "catalog.json"
        old_date = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
        meta_file.write_text(json.dumps({"downloaded_at": old_date}), encoding="utf-8")
        catalog_file.write_text("{}", encoding="utf-8")

        with (
            patch("luzia_finance.sec_edgar.catalog._CATALOG_FILE", catalog_file),
            patch("luzia_finance.sec_edgar.catalog._CATALOG_META", meta_file),
            patch("luzia_finance.sec_edgar.catalog.SEC_CATALOG_TTL_DAYS", 7),
        ):
            from luzia_finance.sec_edgar.catalog import _catalog_is_fresh

            assert not _catalog_is_fresh()

    def test_catalog_fresh_when_recent(self, tmp_path):
        meta_file = tmp_path / "catalog_meta.json"
        catalog_file = tmp_path / "catalog.json"
        recent_date = datetime.now(timezone.utc).isoformat()
        meta_file.write_text(
            json.dumps({"downloaded_at": recent_date}), encoding="utf-8"
        )
        catalog_file.write_text("{}", encoding="utf-8")

        with (
            patch("luzia_finance.sec_edgar.catalog._CATALOG_FILE", catalog_file),
            patch("luzia_finance.sec_edgar.catalog._CATALOG_META", meta_file),
            patch("luzia_finance.sec_edgar.catalog.SEC_CATALOG_TTL_DAYS", 7),
        ):
            from luzia_finance.sec_edgar.catalog import _catalog_is_fresh

            assert _catalog_is_fresh()


class TestLookupCik:
    def _make_catalog(self) -> dict:
        return {
            "0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."},
            "1": {"cik_str": 789019, "ticker": "MSFT", "title": "Microsoft Corp"},
            "2": {"cik_str": 1318605, "ticker": "TSLA", "title": "Tesla Inc"},
        }

    def test_lookup_returns_padded_cik_for_aapl(self, tmp_path):
        catalog = self._make_catalog()
        catalog_file = tmp_path / "catalog.json"
        meta_file = tmp_path / "catalog_meta.json"
        catalog_file.write_text(json.dumps(catalog), encoding="utf-8")
        recent = datetime.now(timezone.utc).isoformat()
        meta_file.write_text(json.dumps({"downloaded_at": recent}), encoding="utf-8")

        with (
            patch("luzia_finance.sec_edgar.catalog._CATALOG_FILE", catalog_file),
            patch("luzia_finance.sec_edgar.catalog._CATALOG_META", meta_file),
            patch("luzia_finance.sec_edgar.catalog.SEC_CATALOG_TTL_DAYS", 7),
        ):
            from luzia_finance.sec_edgar.catalog import lookup_cik

            result = lookup_cik("AAPL")
        assert result == "0000320193"

    def test_lookup_case_insensitive(self, tmp_path):
        catalog = self._make_catalog()
        catalog_file = tmp_path / "catalog.json"
        meta_file = tmp_path / "catalog_meta.json"
        catalog_file.write_text(json.dumps(catalog), encoding="utf-8")
        recent = datetime.now(timezone.utc).isoformat()
        meta_file.write_text(json.dumps({"downloaded_at": recent}), encoding="utf-8")

        with (
            patch("luzia_finance.sec_edgar.catalog._CATALOG_FILE", catalog_file),
            patch("luzia_finance.sec_edgar.catalog._CATALOG_META", meta_file),
            patch("luzia_finance.sec_edgar.catalog.SEC_CATALOG_TTL_DAYS", 7),
        ):
            from luzia_finance.sec_edgar.catalog import lookup_cik

            result = lookup_cik("aapl")
        assert result == "0000320193"

    def test_lookup_returns_none_for_unknown_ticker(self, tmp_path):
        catalog = self._make_catalog()
        catalog_file = tmp_path / "catalog.json"
        meta_file = tmp_path / "catalog_meta.json"
        catalog_file.write_text(json.dumps(catalog), encoding="utf-8")
        recent = datetime.now(timezone.utc).isoformat()
        meta_file.write_text(json.dumps({"downloaded_at": recent}), encoding="utf-8")

        with (
            patch("luzia_finance.sec_edgar.catalog._CATALOG_FILE", catalog_file),
            patch("luzia_finance.sec_edgar.catalog._CATALOG_META", meta_file),
            patch("luzia_finance.sec_edgar.catalog.SEC_CATALOG_TTL_DAYS", 7),
        ):
            from luzia_finance.sec_edgar.catalog import lookup_cik

            result = lookup_cik("BBVA")
        assert result is None

    def test_lookup_returns_none_when_catalog_unavailable(self, tmp_path):
        catalog_file = tmp_path / "catalog.json"  # does not exist
        meta_file = tmp_path / "catalog_meta.json"  # does not exist

        with (
            patch("luzia_finance.sec_edgar.catalog._CATALOG_FILE", catalog_file),
            patch("luzia_finance.sec_edgar.catalog._CATALOG_META", meta_file),
            patch("luzia_finance.sec_edgar.catalog.SEC_CATALOG_TTL_DAYS", 7),
            patch(
                "luzia_finance.sec_edgar.catalog._download_catalog",
                side_effect=Exception("red"),
            ),
        ):
            from luzia_finance.sec_edgar.catalog import lookup_cik

            result = lookup_cik("AAPL")
        assert result is None

    def test_lookup_tsla_padded(self, tmp_path):
        catalog = self._make_catalog()
        catalog_file = tmp_path / "catalog.json"
        meta_file = tmp_path / "catalog_meta.json"
        catalog_file.write_text(json.dumps(catalog), encoding="utf-8")
        recent = datetime.now(timezone.utc).isoformat()
        meta_file.write_text(json.dumps({"downloaded_at": recent}), encoding="utf-8")

        with (
            patch("luzia_finance.sec_edgar.catalog._CATALOG_FILE", catalog_file),
            patch("luzia_finance.sec_edgar.catalog._CATALOG_META", meta_file),
            patch("luzia_finance.sec_edgar.catalog.SEC_CATALOG_TTL_DAYS", 7),
        ):
            from luzia_finance.sec_edgar.catalog import lookup_cik

            result = lookup_cik("TSLA")
        assert result == "0001318605"
        assert len(result) == 10
