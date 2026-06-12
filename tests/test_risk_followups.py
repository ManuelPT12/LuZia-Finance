"""Tests de las respuestas de riesgo deterministas (individual y comparada)."""

from luzia_finance.agents.risk_answer import (
    summarize_risks_comparison,
    summarize_risks_single,
)
from luzia_finance.analytics.metrics import RiskMetrics
from luzia_finance.comparison.schema import AssetComparison, ComparisonResult


def _metrics(vol=0.42, var=-0.035, dd=-0.55):
    return RiskMetrics(
        volatility_annualized=vol,
        var_95_hist=var,
        max_drawdown=dd,
        mean_return_annualized=0.12,
        n_periods=252,
        simulated=False,
        note="x",
    )


class TestSingle:
    def test_contains_header_and_metrics(self):
        text = summarize_risks_single("TSLA", "Tesla Inc.", _metrics(), "1y")
        assert "Riesgos principales de Tesla Inc. (TSLA)" in text
        assert "Volatilidad" in text
        assert "drawdown" in text.lower()
        assert "VaR" in text

    def test_period_is_accented(self):
        text = summarize_risks_single("TSLA", "Tesla Inc.", _metrics(), "1y")
        assert "1 año" in text

    def test_no_advice(self):
        text = summarize_risks_single("TSLA", "Tesla Inc.", _metrics(), "1y").lower()
        assert "no constituye asesoramiento" in text
        for forbidden in ("te recomiendo comprar", "deberías comprar"):
            assert forbidden not in text

    def test_simulated_flag_adds_note(self):
        m = _metrics()
        m.simulated = True
        text = summarize_risks_single("ZZZ", "ZZZ", m, "1y")
        assert "simuladas" in text.lower()


def _comparison():
    return ComparisonResult(
        assets=[
            AssetComparison(
                ticker="TSLA",
                name="Tesla Inc.",
                dates=[],
                closes_base100=[],
                total_return_pct=10.0,
                annualized_volatility_pct=45.0,
                max_drawdown_pct=-55.0,
                annualized_return_pct=12.0,
                var_95_daily_pct=-3.5,
            ),
            AssetComparison(
                ticker="MSFT",
                name="Microsoft",
                dates=[],
                closes_base100=[],
                total_return_pct=20.0,
                annualized_volatility_pct=25.0,
                max_drawdown_pct=-30.0,
                annualized_return_pct=18.0,
                var_95_daily_pct=-2.1,
            ),
        ],
        period="1y",
        sessions_count=250,
        warning=None,
        generated_at="2024-01-01",
        requested_period="1y",
    )


class TestComparison:
    def test_both_assets_present(self):
        text = summarize_risks_comparison(_comparison())
        assert "Tesla Inc. (TSLA)" in text
        assert "Microsoft (MSFT)" in text

    def test_differences_section(self):
        text = summarize_risks_comparison(_comparison())
        assert "Diferencias principales" in text
        # Tesla es el de mayor volatilidad y mayor caida.
        assert "Mayor volatilidad histórica: Tesla" in text

    def test_disclaimer(self):
        text = summarize_risks_comparison(_comparison()).lower()
        assert "no constituye asesoramiento" in text
