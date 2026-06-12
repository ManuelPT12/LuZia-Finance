"""Tests de carga de universos educativos (Etapa 7)."""

import pytest

from luzia_finance.screener.universes import (
    KNOWN_UNIVERSES,
    UniverseError,
    available_universes,
    load_universe,
)


class TestLoad:
    def test_all_known_universes_load(self):
        for uid in KNOWN_UNIVERSES:
            uni = load_universe(uid)
            assert uni.id == uid
            assert uni.tickers
            assert uni.limitation

    def test_available_universes(self):
        avail = available_universes()
        for uid in KNOWN_UNIVERSES:
            assert uid in avail

    def test_unknown_universe_raises(self):
        with pytest.raises(UniverseError):
            load_universe("no_existe")

    def test_metadata_present(self):
        uni = load_universe("technology_demo")
        assert uni.name
        assert uni.description
        assert uni.updated_at
        assert uni.limitation

    def test_limitation_says_educational(self):
        uni = load_universe("sp500_sample")
        assert "educativ" in uni.limitation.lower()

    def test_sp500_not_presented_as_full(self):
        uni = load_universe("sp500_sample")
        assert "no es el s&p 500 completo" in uni.limitation.lower()

    def test_tickers_deduplicated_and_upper(self):
        uni = load_universe("technology_demo")
        assert len(uni.tickers) == len(set(uni.tickers))
        assert all(t == t.upper() for t in uni.tickers)
