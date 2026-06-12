import logging
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class DataStatus(str, Enum):
    FULL = "full"
    LIMITED = "limited"
    UNKNOWN = "unknown"


@dataclass
class AssetInfo:
    ticker: str
    name: str
    sector: str
    status: DataStatus


_KNOWN_ASSETS: dict[str, dict[str, str]] = {
    # Big tech
    "AAPL": {"name": "Apple Inc.", "sector": "Technology"},
    "MSFT": {"name": "Microsoft Corp.", "sector": "Technology"},
    "GOOGL": {"name": "Alphabet Inc.", "sector": "Technology"},
    "AMZN": {"name": "Amazon.com Inc.", "sector": "Consumer Discretionary"},
    "TSLA": {"name": "Tesla Inc.", "sector": "Consumer Discretionary"},
    "NVDA": {"name": "NVIDIA Corp.", "sector": "Technology"},
    "META": {"name": "Meta Platforms Inc.", "sector": "Communication Services"},
    # Semiconductores
    "AMD": {"name": "Advanced Micro Devices Inc.", "sector": "Technology"},
    "INTC": {"name": "Intel Corp.", "sector": "Technology"},
    "QCOM": {"name": "Qualcomm Inc.", "sector": "Technology"},
    "AVGO": {"name": "Broadcom Inc.", "sector": "Technology"},
    "TSM": {"name": "Taiwan Semiconductor Manufacturing Co.", "sector": "Technology"},
    # Software
    "CRM": {"name": "Salesforce Inc.", "sector": "Technology"},
    "ORCL": {"name": "Oracle Corp.", "sector": "Technology"},
    "SAP": {"name": "SAP SE", "sector": "Technology"},
    "ADBE": {"name": "Adobe Inc.", "sector": "Technology"},
    # Finanzas
    "JPM": {"name": "JPMorgan Chase & Co.", "sector": "Financials"},
    "BRK.B": {"name": "Berkshire Hathaway Inc.", "sector": "Financials"},
    "V": {"name": "Visa Inc.", "sector": "Financials"},
    "MA": {"name": "Mastercard Inc.", "sector": "Financials"},
    "PYPL": {"name": "PayPal Holdings Inc.", "sector": "Financials"},
    "GS": {"name": "Goldman Sachs Group Inc.", "sector": "Financials"},
    "MS": {"name": "Morgan Stanley", "sector": "Financials"},
    "BAC": {"name": "Bank of America Corp.", "sector": "Financials"},
    "WFC": {"name": "Wells Fargo & Company", "sector": "Financials"},
    "C": {"name": "Citigroup Inc.", "sector": "Financials"},
    # Salud
    "JNJ": {"name": "Johnson & Johnson", "sector": "Healthcare"},
    "PFE": {"name": "Pfizer Inc.", "sector": "Healthcare"},
    "MRNA": {"name": "Moderna Inc.", "sector": "Healthcare"},
    "ABBV": {"name": "AbbVie Inc.", "sector": "Healthcare"},
    # Consumo y medios
    "WMT": {"name": "Walmart Inc.", "sector": "Consumer Staples"},
    "NFLX": {"name": "Netflix Inc.", "sector": "Communication Services"},
    "DIS": {"name": "Walt Disney Co.", "sector": "Communication Services"},
    "UBER": {"name": "Uber Technologies Inc.", "sector": "Consumer Discretionary"},
    "SPOT": {"name": "Spotify Technology S.A.", "sector": "Communication Services"},
    "SHOP": {"name": "Shopify Inc.", "sector": "Consumer Discretionary"},
    # Energia
    "XOM": {"name": "Exxon Mobil Corp.", "sector": "Energy"},
    "CVX": {"name": "Chevron Corp.", "sector": "Energy"},
    "SHEL": {"name": "Shell plc", "sector": "Energy"},
    # Espana e indices
    "IBEX": {"name": "IBEX 35 Index", "sector": "Index"},
    "SAN": {"name": "Banco Santander S.A.", "sector": "Financials"},
    "ITX": {"name": "Inditex S.A.", "sector": "Consumer Discretionary"},
    "BBVA": {"name": "Banco Bilbao Vizcaya Argentaria S.A.", "sector": "Financials"},
    "TEF": {"name": "Telefonica S.A.", "sector": "Communication Services"},
    "REP": {"name": "Repsol S.A.", "sector": "Energy"},
    "IBE": {"name": "Iberdrola S.A.", "sector": "Utilities"},
    "AMS": {"name": "Amadeus IT Group S.A.", "sector": "Technology"},
}


def _augment_with_catalog() -> None:
    """Anade los descriptores del catalogo (materias primas y ETFs proxy) al
    conjunto de activos conocidos, para que el resolver devuelva nombre y sector
    coherentes sin duplicar la metadata.
    """
    from luzia_finance.catalog.descriptor import ASSET_CATALOG

    _SECTOR_BY_TYPE = {
        "commodity_future": "Materias primas",
        "commodity_etf": "Materias primas",
        "index_fund_proxy": "ETF indexado",
        "etf": "ETF",
    }
    for symbol, desc in ASSET_CATALOG.items():
        _KNOWN_ASSETS.setdefault(
            symbol,
            {
                "name": desc.display_name,
                "sector": _SECTOR_BY_TYPE.get(desc.asset_type, desc.category),
            },
        )


_augment_with_catalog()


def resolve_ticker(ticker: str) -> AssetInfo:
    ticker_upper = ticker.upper()
    if ticker_upper in _KNOWN_ASSETS:
        info = _KNOWN_ASSETS[ticker_upper]
        logger.info(
            "Ticker %s resolved: %s (%s)", ticker_upper, info["name"], info["sector"]
        )
        return AssetInfo(
            ticker=ticker_upper,
            name=info["name"],
            sector=info["sector"],
            status=DataStatus.FULL,
        )
    logger.warning(
        "Ticker %s not found in known assets. Proceeding with unknown status.",
        ticker_upper,
    )
    return AssetInfo(
        ticker=ticker_upper,
        name=ticker_upper,
        sector="Desconocido",
        status=DataStatus.UNKNOWN,
    )
