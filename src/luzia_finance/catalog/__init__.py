"""Catalogo local versionado de descriptores de activos.

Centraliza la metadata de los instrumentos soportados (acciones, ETFs proxy de
estrategias indexadas y futuros de materias primas) para que el resto del sistema
muestre siempre instrumento, simbolo, tipo, categoria, fuente y limitaciones de
forma coherente. No accede a la red: es estatico y testeable.
"""

from luzia_finance.catalog.descriptor import (
    ASSET_CATALOG,
    COMMODITY_UNIVERSE_NOTE,
    INDEX_FUND_UNIVERSE_NOTE,
    AssetDescriptor,
    describe_asset,
    descriptor_caption,
    futures_note,
    is_commodity,
    is_future,
    is_index_proxy,
    name_to_symbol,
)

__all__ = [
    "ASSET_CATALOG",
    "AssetDescriptor",
    "COMMODITY_UNIVERSE_NOTE",
    "INDEX_FUND_UNIVERSE_NOTE",
    "describe_asset",
    "descriptor_caption",
    "futures_note",
    "is_commodity",
    "is_future",
    "is_index_proxy",
    "name_to_symbol",
]
