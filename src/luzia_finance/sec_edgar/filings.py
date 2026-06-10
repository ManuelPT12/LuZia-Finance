"""Consulta la API de submissions de SEC EDGAR para obtener el ultimo 10-K."""

import logging
from dataclasses import dataclass

from luzia_finance.sec_edgar.client import SECClientError, get

logger = logging.getLogger(__name__)

_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik_padded}.json"


@dataclass
class FilingInfo:
    cik: str
    company_name: str
    form: str
    filed: str
    accession_number: str
    primary_document: str
    document_url: str


def get_latest_filing(cik_padded: str, form: str = "10-K") -> FilingInfo | None:
    """Devuelve el ultimo filing del tipo indicado para el CIK dado, o None."""
    url = _SUBMISSIONS_URL.format(cik_padded=cik_padded)
    try:
        resp = get(url)
        data = resp.json()
    except (SECClientError, Exception) as exc:
        logger.warning("Error obteniendo submissions para CIK %s: %s", cik_padded, exc)
        return None

    company_name: str = data.get("name", "")
    recent: dict = data.get("filings", {}).get("recent", {})
    forms: list = recent.get("form", [])
    dates: list = recent.get("filingDate", [])
    accessions: list = recent.get("accessionNumber", [])
    docs: list = recent.get("primaryDocument", [])

    for i, f in enumerate(forms):
        if f == form:
            acc: str = accessions[i]
            acc_nodashes = acc.replace("-", "")
            cik_int = int(cik_padded)
            primary_doc: str = docs[i]
            doc_url = (
                f"https://www.sec.gov/Archives/edgar/data"
                f"/{cik_int}/{acc_nodashes}/{primary_doc}"
            )
            return FilingInfo(
                cik=cik_padded,
                company_name=company_name,
                form=form,
                filed=dates[i],
                accession_number=acc,
                primary_document=primary_doc,
                document_url=doc_url,
            )

    logger.info("No se encontro %s para CIK %s.", form, cik_padded)
    return None
