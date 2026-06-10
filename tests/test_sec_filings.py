"""Tests del modulo de filings SEC EDGAR."""

from unittest.mock import MagicMock, patch


def _make_submissions_data(with_10k: bool = True) -> dict:
    data = {
        "name": "Apple Inc.",
        "filings": {
            "recent": {
                "form": [],
                "filingDate": [],
                "accessionNumber": [],
                "primaryDocument": [],
            }
        },
    }
    if with_10k:
        data["filings"]["recent"]["form"] = ["10-K", "10-Q"]
        data["filings"]["recent"]["filingDate"] = ["2024-11-01", "2024-08-02"]
        data["filings"]["recent"]["accessionNumber"] = [
            "0000320193-24-000123",
            "0000320193-24-000100",
        ]
        data["filings"]["recent"]["primaryDocument"] = [
            "aapl-20240928.htm",
            "aapl-20240629.htm",
        ]
    return data


class TestGetLatestFiling:
    def test_returns_filing_info_for_aapl(self):
        mock_resp = MagicMock()
        mock_resp.json.return_value = _make_submissions_data(with_10k=True)

        with patch("luzia_finance.sec_edgar.filings.get", return_value=mock_resp):
            from luzia_finance.sec_edgar.filings import get_latest_filing

            result = get_latest_filing("0000320193", form="10-K")

        assert result is not None
        assert result.form == "10-K"
        assert result.filed == "2024-11-01"
        assert result.accession_number == "0000320193-24-000123"
        assert result.company_name == "Apple Inc."

    def test_document_url_uses_nodashes_accession(self):
        mock_resp = MagicMock()
        mock_resp.json.return_value = _make_submissions_data(with_10k=True)

        with patch("luzia_finance.sec_edgar.filings.get", return_value=mock_resp):
            from luzia_finance.sec_edgar.filings import get_latest_filing

            result = get_latest_filing("0000320193")

        assert result is not None
        assert "000032019324000123" in result.document_url
        # El accession sin guiones debe aparecer como directorio en la URL
        url_parts = result.document_url.split("/")
        acc_dir = [p for p in url_parts if len(p) == 18 and p.isdigit()]
        assert len(acc_dir) == 1
        assert acc_dir[0] == "000032019324000123"

    def test_document_url_uses_unpadded_cik(self):
        mock_resp = MagicMock()
        mock_resp.json.return_value = _make_submissions_data(with_10k=True)

        with patch("luzia_finance.sec_edgar.filings.get", return_value=mock_resp):
            from luzia_finance.sec_edgar.filings import get_latest_filing

            result = get_latest_filing("0000320193")

        assert result is not None
        assert "/data/320193/" in result.document_url

    def test_returns_none_when_no_10k(self):
        mock_resp = MagicMock()
        mock_resp.json.return_value = _make_submissions_data(with_10k=False)

        with patch("luzia_finance.sec_edgar.filings.get", return_value=mock_resp):
            from luzia_finance.sec_edgar.filings import get_latest_filing

            result = get_latest_filing("0000320193")

        assert result is None

    def test_returns_none_on_network_error(self):
        from luzia_finance.sec_edgar.client import SECClientError

        with patch(
            "luzia_finance.sec_edgar.filings.get", side_effect=SECClientError("timeout")
        ):
            from luzia_finance.sec_edgar.filings import get_latest_filing

            result = get_latest_filing("0000320193")

        assert result is None

    def test_cik_stored_in_filing_info(self):
        mock_resp = MagicMock()
        mock_resp.json.return_value = _make_submissions_data(with_10k=True)

        with patch("luzia_finance.sec_edgar.filings.get", return_value=mock_resp):
            from luzia_finance.sec_edgar.filings import get_latest_filing

            result = get_latest_filing("0000320193")

        assert result is not None
        assert result.cik == "0000320193"
