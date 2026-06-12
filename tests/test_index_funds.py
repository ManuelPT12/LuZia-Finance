"""Tests deterministas de soporte de ETFs proxy de estrategias indexadas."""

from unittest.mock import MagicMock, patch

from luzia_finance.agents.planner_agent import build_plan
from luzia_finance.catalog.descriptor import asset_limitation, describe_asset
from luzia_finance.llm.intent_router import (
    extract_tickers,
    extract_universe,
    route_intent,
)
from luzia_finance.screener.schema import Universe
from luzia_finance.screener.service import screen_assets
from luzia_finance.screener.universes import load_universe

_ETFS = ["SPY", "VOO", "QQQ", "VT", "VTI", "VEA", "IEMG"]


class TestETFSymbols:
    def test_known_tickers(self):
        for s in _ETFS:
            assert extract_tickers(f"analiza {s}") == [s]

    def test_spy(self):
        assert extract_tickers("estudio de SPY") == ["SPY"]

    def test_voo(self):
        assert extract_tickers("VOO") == ["VOO"]

    def test_qqq(self):
        assert extract_tickers("QQQ") == ["QQQ"]

    def test_vt(self):
        assert extract_tickers("VT") == ["VT"]


class TestETFUniverse:
    def test_universe_loads(self):
        uni = load_universe("index_funds_demo")
        assert set(uni.tickers) == set(_ETFS)
        assert "proxy" in uni.limitation.lower()

    def test_universe_recognized(self):
        assert extract_universe("fondos indexados") == "index_funds_demo"
        assert extract_universe("etfs con menor volatilidad") == "index_funds_demo"


class TestETFRouting:
    def test_overview_etf(self):
        plan = build_plan("como va SPY?")
        assert plan.intent == "market_overview"
        assert plan.assets == ["SPY"]

    def test_comparison_etfs(self):
        plan = build_plan("compara VOO, SPY y QQQ en cinco anos")
        assert set(plan.assets) == {"VOO", "SPY", "QQQ"}
        assert plan.period == "5y"

    def test_screener_etfs(self):
        msg = "que etfs indexados han tenido mayor rentabilidad historica"
        assert route_intent(msg) == "screener"
        assert extract_universe(msg) == "index_funds_demo"


class TestProxyDistinction:
    def test_proxy_limitation_text(self):
        lim = asset_limitation("VTI")
        assert lim is not None
        assert "no es un fondo indexado tradicional" in lim.lower()

    def test_type(self):
        assert describe_asset("QQQ").asset_type == "index_fund_proxy"


class TestSecNotRunByDefault:
    def test_etf_analysis_skips_sec(self):
        plan = build_plan("hazme un estudio historico de VTI en 2y")
        assert "get_sec_evidence" not in [t.name for t in plan.tools]


def _series(closes):
    recs = []
    for i, c in enumerate(closes):
        r = MagicMock()
        r.close = c
        r.volume = 1_000_000
        r.date = f"2024-03-{i + 1:02d}"
        recs.append(r)
    s = MagicMock()
    s.records = recs
    s.is_empty.return_value = len(recs) == 0
    s.source = "yfinance"
    return s


class TestETFScreener:
    def test_screen_etfs(self):
        from luzia_finance.core.resolver import resolve_ticker

        data = {
            "SPY": _series([100 + i for i in range(30)]),
            "QQQ": _series([100 + i * 2 for i in range(30)]),
            "VT": _series([100 + i * 0.5 for i in range(30)]),
        }
        uni = Universe(
            id="index_funds_demo",
            name="ETFs proxy",
            description="d",
            tickers=["SPY", "QQQ", "VT"],
            updated_at="2026-06-12",
            limitation="ETFs proxy de estrategias indexadas.",
        )
        with (
            patch("luzia_finance.screener.service.load_universe", return_value=uni),
            patch(
                "luzia_finance.screener.service.get_prices",
                side_effect=lambda t, p: data.get(t),
            ),
            patch(
                "luzia_finance.screener.service.resolve_ticker",
                side_effect=resolve_ticker,
            ),
        ):
            r = screen_assets("index_funds_demo", criterion="historical_return")
        assert r.entries[0].ticker == "QQQ"
