"""Tests deterministas de soporte de materias primas (metales y energia).

Cubre router, extraccion de simbolos, universo, planner (overview/comparacion),
no aplicacion de SEC EDGAR y screener de commodities con precios simulados.
"""

from unittest.mock import MagicMock, patch

from luzia_finance.agents.planner_agent import build_plan
from luzia_finance.llm.intent_router import (
    extract_tickers,
    extract_universe,
    route_intent,
)
from luzia_finance.screener.schema import Universe
from luzia_finance.screener.service import screen_assets
from luzia_finance.screener.universes import load_universe


class TestCommoditySymbols:
    def test_oro(self):
        assert extract_tickers("como va el oro?") == ["GC=F"]

    def test_plata(self):
        assert extract_tickers("analiza la plata") == ["SI=F"]

    def test_wti(self):
        assert "CL=F" in extract_tickers("petroleo wti")

    def test_brent(self):
        assert "BZ=F" in extract_tickers("petroleo brent")

    def test_gas_natural(self):
        assert "NG=F" in extract_tickers("gas natural")

    def test_cobre(self):
        assert extract_tickers("precio del cobre") == ["HG=F"]


class TestCommodityRouting:
    def test_overview_oro(self):
        assert route_intent("como va el oro?") == "market_overview"
        plan = build_plan("como va el oro?")
        assert plan.intent == "market_overview"
        assert plan.assets == ["GC=F"]

    def test_oro_vs_plata(self):
        assert route_intent("compara oro y plata en cinco anos") == "company_comparison"
        plan = build_plan("compara oro y plata en cinco anos")
        assert plan.assets == ["GC=F", "SI=F"]
        assert plan.period == "5y"

    def test_wti_vs_gas(self):
        plan = build_plan("compara petroleo wti y gas natural en el ultimo ano")
        assert set(plan.assets) == {"CL=F", "NG=F"}

    def test_screener_commodities_route(self):
        msg = "materias primas con mayor rentabilidad historica en dos anos"
        assert route_intent(msg) == "screener"
        assert extract_universe(msg) == "commodities_demo"


class TestCommodityUniverse:
    def test_universe_loads(self):
        uni = load_universe("commodities_demo")
        assert uni.tickers == ["GC=F", "SI=F", "CL=F", "BZ=F", "NG=F", "HG=F"]
        assert "futuros" in uni.limitation.lower()


class TestSecNotApplied:
    def test_commodity_analysis_skips_sec(self):
        plan = build_plan("hazme un analisis de oro en 2y")
        tool_names = [t.name for t in plan.tools]
        assert "get_sec_evidence" not in tool_names

    def test_equity_still_has_sec(self):
        plan = build_plan("hazme un analisis de Apple en 2y")
        tool_names = [t.name for t in plan.tools]
        assert "get_sec_evidence" in tool_names


def _series(closes, volume=10_000):
    recs = []
    for i, c in enumerate(closes):
        r = MagicMock()
        r.close = c
        r.volume = volume
        r.date = f"2024-02-{i + 1:02d}"
        recs.append(r)
    s = MagicMock()
    s.records = recs
    s.is_empty.return_value = len(recs) == 0
    s.source = "yfinance"
    return s


def _info(ticker):
    from luzia_finance.core.resolver import resolve_ticker

    return resolve_ticker(ticker)


class TestCommodityScreener:
    def test_screen_commodities_with_mocked_prices(self):
        data = {
            "GC=F": _series([100 + i * 2 for i in range(30)]),
            "SI=F": _series([100 + i * 0.3 for i in range(30)]),
            "CL=F": _series([100 - i for i in range(30)]),
        }
        uni = Universe(
            id="commodities_demo",
            name="Materias primas",
            description="d",
            tickers=["GC=F", "SI=F", "CL=F"],
            updated_at="2026-06-12",
            limitation="Universo educativo estatico.",
        )
        with (
            patch("luzia_finance.screener.service.load_universe", return_value=uni),
            patch(
                "luzia_finance.screener.service.get_prices",
                side_effect=lambda t, p: data.get(t),
            ),
            patch("luzia_finance.screener.service.resolve_ticker", side_effect=_info),
        ):
            r = screen_assets(
                "commodities_demo", criterion="historical_return", top_n=3
            )
        assert r.entries[0].ticker == "GC=F"
        assert r.universe_id == "commodities_demo"
