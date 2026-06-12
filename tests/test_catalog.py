"""Tests del catalogo de descriptores de activos (materias primas y ETFs proxy).

Deterministas: el catalogo es estatico y no accede a la red.
"""

from luzia_finance.catalog.descriptor import (
    ASSET_CATALOG,
    COMMODITY_UNIVERSE_NOTE,
    INDEX_FUND_UNIVERSE_NOTE,
    AssetDescriptor,
    asset_limitation,
    describe_asset,
    descriptor_caption,
    futures_note,
    is_commodity,
    is_future,
    is_index_proxy,
    name_to_symbol,
    names_to_symbols,
)

_COMMODITIES = ["GC=F", "SI=F", "CL=F", "BZ=F", "NG=F", "HG=F"]
_ETFS = ["SPY", "VOO", "QQQ", "VT", "VTI", "VEA", "IEMG"]


class TestCommodityDescriptors:
    def test_all_present(self):
        for s in _COMMODITIES:
            assert s in ASSET_CATALOG

    def test_type_is_commodity_future(self):
        for s in _COMMODITIES:
            d = describe_asset(s)
            assert d.asset_type == "commodity_future"
            assert is_commodity(s)
            assert is_future(s)
            assert not is_index_proxy(s)

    def test_oro_metadata(self):
        d = describe_asset("GC=F")
        assert isinstance(d, AssetDescriptor)
        assert d.category == "Metales preciosos"
        assert "yfinance" in d.source

    def test_future_warning_present(self):
        note = futures_note("CL=F")
        assert note is not None and "futuros" in note.lower()
        assert asset_limitation("GC=F") is not None


class TestETFDescriptors:
    def test_all_present(self):
        for s in _ETFS:
            assert s in ASSET_CATALOG

    def test_type_is_index_proxy(self):
        for s in _ETFS:
            assert describe_asset(s).asset_type == "index_fund_proxy"
            assert is_index_proxy(s)
            assert not is_future(s)

    def test_proxy_distinct_from_traditional_fund(self):
        # La limitacion debe aclarar que un ETF proxy no es un fondo tradicional.
        lim = asset_limitation("VOO")
        assert lim is not None
        assert "no es un fondo indexado tradicional" in lim.lower()

    def test_future_note_none_for_etf(self):
        assert futures_note("SPY") is None


class TestNameMapping:
    def test_single_name(self):
        assert name_to_symbol("como va el oro?") == "GC=F"
        assert name_to_symbol("precio del cobre") == "HG=F"
        assert name_to_symbol("petroleo brent hoy") == "BZ=F"
        assert name_to_symbol("petroleo wti") == "CL=F"

    def test_multiple_names_order(self):
        syms = names_to_symbols("compara oro y plata")
        assert syms == ["GC=F", "SI=F"]

    def test_unknown(self):
        assert name_to_symbol("hola que tal") is None


class TestCaptionsAndNotes:
    def test_caption_contains_fields(self):
        cap = descriptor_caption("GC=F")
        for token in ("Instrumento", "Simbolo", "Tipo", "Categoria", "Fuente"):
            assert token in cap

    def test_universe_notes(self):
        assert "futuros" in COMMODITY_UNIVERSE_NOTE.lower()
        assert "proxy" in INDEX_FUND_UNIVERSE_NOTE.lower()

    def test_unknown_descriptor(self):
        d = describe_asset("ZZZZ")
        assert d.asset_type == "unknown"
        assert futures_note("ZZZZ") is None
