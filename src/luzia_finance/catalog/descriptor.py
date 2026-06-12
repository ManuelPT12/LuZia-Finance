"""Descriptores de activos: tipo, categoria, fuente, notas y limitaciones.

Los simbolos de futuros de materias primas (GC=F, CL=F, ...) y los ETFs proxy de
estrategias indexadas (SPY, VOO, QQQ, ...) se han verificado contra yfinance antes
de incluirlos. El catalogo es estatico y versionado; no realiza llamadas de red.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

AssetType = Literal[
    "equity",
    "etf",
    "index_fund_proxy",
    "commodity_future",
    "commodity_etf",
    "index",
    "unknown",
]

# Nota obligatoria del universo de materias primas.
COMMODITY_UNIVERSE_NOTE = (
    "Universo educativo estatico. Los futuros y los ETFs proxy no son equivalentes "
    "y pueden comportarse de forma distinta."
)

# Nota obligatoria del universo de ETFs proxy de estrategias indexadas.
INDEX_FUND_UNIVERSE_NOTE = (
    "Para facilitar la comparacion historica, LuzIA Finance utiliza ETFs liquidos "
    "como proxy de estrategias indexadas. Un ETF cotizado y un fondo indexado "
    "tradicional no son exactamente el mismo producto."
)

_FUTURE_LIMITATION = (
    "Instrumento de futuros (contrato continuo). El precio refleja el contrato de "
    "futuros, no el precio spot del subyacente; puede diferir por roll y "
    "estructura de plazos (contango/backwardation)."
)

_INDEX_PROXY_LIMITATION = (
    "ETF cotizado usado como proxy de una estrategia indexada. No es un fondo "
    "indexado tradicional ni el indice oficial; replica con tracking error y "
    "costes propios."
)


@dataclass(frozen=True)
class AssetDescriptor:
    symbol: str
    display_name: str
    asset_type: AssetType
    category: str
    source: str
    notes: str


def _commodity(symbol: str, name: str, category: str, notes: str) -> AssetDescriptor:
    return AssetDescriptor(
        symbol=symbol,
        display_name=name,
        asset_type="commodity_future",
        category=category,
        source="yfinance (futuro continuo)",
        notes=notes,
    )


def _index_proxy(symbol: str, name: str, category: str, notes: str) -> AssetDescriptor:
    return AssetDescriptor(
        symbol=symbol,
        display_name=name,
        asset_type="index_fund_proxy",
        category=category,
        source="yfinance",
        notes=notes,
    )


# Catalogo estatico verificado contra yfinance.
ASSET_CATALOG: dict[str, AssetDescriptor] = {
    # --- Materias primas, metales y energia (futuros continuos) ---
    "GC=F": _commodity(
        "GC=F",
        "Oro (futuro continuo)",
        "Metales preciosos",
        "Futuro del oro COMEX. Proxy educativo del precio del oro.",
    ),
    "SI=F": _commodity(
        "SI=F",
        "Plata (futuro continuo)",
        "Metales preciosos",
        "Futuro de la plata COMEX.",
    ),
    "CL=F": _commodity(
        "CL=F",
        "Petroleo WTI (futuro continuo)",
        "Energia",
        "Futuro del crudo West Texas Intermediate (NYMEX).",
    ),
    "BZ=F": _commodity(
        "BZ=F",
        "Petroleo Brent (futuro continuo)",
        "Energia",
        "Futuro del crudo Brent (ICE).",
    ),
    "NG=F": _commodity(
        "NG=F",
        "Gas natural (futuro continuo)",
        "Energia",
        "Futuro del gas natural Henry Hub (NYMEX).",
    ),
    "HG=F": _commodity(
        "HG=F",
        "Cobre (futuro continuo)",
        "Metales industriales",
        "Futuro del cobre COMEX.",
    ),
    # --- ETFs proxy de estrategias indexadas ---
    "SPY": _index_proxy(
        "SPY",
        "SPDR S&P 500 ETF Trust",
        "Renta variable EE.UU. (S&P 500)",
        "ETF que replica el indice S&P 500; proxy de estrategia indexada EE.UU.",
    ),
    "VOO": _index_proxy(
        "VOO",
        "Vanguard S&P 500 ETF",
        "Renta variable EE.UU. (S&P 500)",
        "ETF que replica el indice S&P 500; proxy de estrategia indexada EE.UU.",
    ),
    "QQQ": _index_proxy(
        "QQQ",
        "Invesco QQQ Trust (Nasdaq 100)",
        "Renta variable EE.UU. (Nasdaq 100)",
        "ETF que replica el Nasdaq 100; proxy de estrategia indexada tecnologica.",
    ),
    "VT": _index_proxy(
        "VT",
        "Vanguard Total World Stock ETF",
        "Renta variable global",
        "ETF de renta variable mundial; proxy de estrategia indexada global.",
    ),
    "VTI": _index_proxy(
        "VTI",
        "Vanguard Total Stock Market ETF",
        "Renta variable total EE.UU.",
        "ETF del mercado total de EE.UU.; proxy de estrategia indexada amplia.",
    ),
    "VEA": _index_proxy(
        "VEA",
        "Vanguard FTSE Developed Markets ETF",
        "Renta variable desarrollada ex-EE.UU.",
        "ETF de mercados desarrollados fuera de EE.UU.; proxy indexado internacional.",
    ),
    "IEMG": _index_proxy(
        "IEMG",
        "iShares Core MSCI Emerging Markets ETF",
        "Renta variable emergente",
        "ETF de mercados emergentes; proxy de estrategia indexada emergente.",
    ),
}

# Mapeo de nombres naturales (ES) a simbolo. Orden: claves mas especificas primero
# para que extract_ticker/extract_tickers no resuelvan un alias generico antes que
# uno preciso ("petroleo brent" antes que "petroleo").
NAME_ALIASES: list[tuple[str, str]] = [
    ("petroleo brent", "BZ=F"),
    ("petróleo brent", "BZ=F"),
    ("petroleo wti", "CL=F"),
    ("petróleo wti", "CL=F"),
    ("crudo brent", "BZ=F"),
    ("crudo wti", "CL=F"),
    ("gas natural", "NG=F"),
    ("brent", "BZ=F"),
    ("wti", "CL=F"),
    ("petroleo", "CL=F"),
    ("petróleo", "CL=F"),
    ("crudo", "CL=F"),
    ("plata", "SI=F"),
    ("cobre", "HG=F"),
    ("el oro", "GC=F"),
    ("del oro", "GC=F"),
    ("oro", "GC=F"),
]


def name_to_symbol(message_lower: str) -> str | None:
    """Devuelve el primer simbolo de materia prima aludido por su nombre, o None."""
    for alias, symbol in NAME_ALIASES:
        if alias in message_lower:
            return symbol
    return None


def names_to_symbols(message_lower: str) -> list[str]:
    """Simbolos de materias primas aludidos por nombre, en orden de aparicion."""
    positions: dict[str, int] = {}
    for alias, symbol in NAME_ALIASES:
        idx = message_lower.find(alias)
        if idx >= 0 and (symbol not in positions or idx < positions[symbol]):
            positions[symbol] = idx
    return [s for s, _ in sorted(positions.items(), key=lambda kv: kv[1])]


def describe_asset(symbol: str) -> AssetDescriptor:
    """Devuelve el descriptor del simbolo. Si no esta en el catalogo, 'unknown'."""
    key = (symbol or "").upper()
    found = ASSET_CATALOG.get(key)
    if found is not None:
        return found
    return AssetDescriptor(
        symbol=key,
        display_name=key,
        asset_type="unknown",
        category="Sin clasificar",
        source="yfinance",
        notes="",
    )


def is_commodity(symbol: str) -> bool:
    return describe_asset(symbol).asset_type in ("commodity_future", "commodity_etf")


def is_future(symbol: str) -> bool:
    return describe_asset(symbol).asset_type == "commodity_future"


def is_index_proxy(symbol: str) -> bool:
    return describe_asset(symbol).asset_type == "index_fund_proxy"


def descriptor_caption(symbol: str) -> str:
    """Linea informativa: instrumento, simbolo, tipo, categoria y fuente."""
    d = describe_asset(symbol)
    type_labels = {
        "equity": "Accion cotizada",
        "etf": "ETF",
        "index_fund_proxy": "ETF proxy de estrategia indexada",
        "commodity_future": "Futuro de materia prima",
        "commodity_etf": "ETF de materia prima",
        "index": "Indice",
        "unknown": "Instrumento",
    }
    return (
        f"Instrumento: {d.display_name} · Simbolo: {d.symbol} · "
        f"Tipo: {type_labels.get(d.asset_type, d.asset_type)} · "
        f"Categoria: {d.category} · Fuente: {d.source}"
    )


def asset_limitation(symbol: str) -> str | None:
    """Limitacion especifica del instrumento (futuro o proxy indexado), o None."""
    d = describe_asset(symbol)
    if d.asset_type == "commodity_future":
        return _FUTURE_LIMITATION
    if d.asset_type == "index_fund_proxy":
        return _INDEX_PROXY_LIMITATION
    return None


def futures_note(symbol: str) -> str | None:
    """Aviso de futuro cuando el simbolo es un futuro de materia prima, o None."""
    if is_future(symbol):
        return (
            "Aviso: instrumento de futuros. El precio mostrado corresponde al "
            "contrato de futuros continuo, no al precio spot del subyacente."
        )
    return None
