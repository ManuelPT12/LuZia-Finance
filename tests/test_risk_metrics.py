import math
import pytest

from luzia_finance.analytics.risk_metrics import (
    annualized_volatility,
    compute_returns,
    historical_var,
    max_drawdown,
    mean_return_annualized,
)

# ---------------------------------------------------------------------------
# Datasets pequenos con valores verificables a mano
# ---------------------------------------------------------------------------

# Serie A: subida constante del 10 % diario
# Retornos: [0.1, 0.1, 0.1, 0.1]
PRICES_CONSTANT_UP = [100.0, 110.0, 121.0, 133.1, 146.41]
RETURNS_CONSTANT_UP = [0.1, 0.1, 0.1, 0.1]

# Serie B: caida brusca y recuperacion
# Precios: [100, 120, 80, 90]
# Retornos: [0.20, -0.3333, 0.125]
# Drawdown: pico en 120, caida a 80: (80-120)/120 = -0.3333
PRICES_DROP = [100.0, 120.0, 80.0, 90.0]

# Serie C: dos precios — caso minimo
PRICES_TWO = [100.0, 80.0]
# Retorno: -0.20

# Serie D: retornos mixtos simetricos, media = 0
RETURNS_SYMMETRIC = [-0.10, -0.05, 0.0, 0.05, 0.10]


# ---------------------------------------------------------------------------
# compute_returns
# ---------------------------------------------------------------------------


class TestComputeReturns:
    def test_single_step_up(self):
        result = compute_returns([100.0, 110.0])
        assert len(result) == 1
        assert result[0] == pytest.approx(0.10)

    def test_single_step_down(self):
        result = compute_returns([200.0, 100.0])
        assert result[0] == pytest.approx(-0.50)

    def test_constant_up_returns(self):
        result = compute_returns(PRICES_CONSTANT_UP)
        assert len(result) == 4
        for r in result:
            assert r == pytest.approx(0.10, rel=1e-6)

    def test_drop_series_returns(self):
        result = compute_returns(PRICES_DROP)
        assert len(result) == 3
        assert result[0] == pytest.approx(0.20)
        assert result[1] == pytest.approx(-1 / 3, rel=1e-6)
        assert result[2] == pytest.approx(0.125)

    def test_single_price_returns_empty(self):
        assert compute_returns([100.0]) == []

    def test_empty_returns_empty(self):
        assert compute_returns([]) == []


# ---------------------------------------------------------------------------
# annualized_volatility
# ---------------------------------------------------------------------------


class TestAnnualizedVolatility:
    def test_constant_returns_zero_vol(self):
        # Retornos identicos -> desviacion tipica = 0 -> volatilidad = 0
        result = annualized_volatility([0.01, 0.01, 0.01, 0.01])
        assert result == pytest.approx(0.0)

    def test_result_is_positive(self):
        result = annualized_volatility(RETURNS_SYMMETRIC)
        assert result > 0

    def test_annualization_factor(self):
        # vol_diaria * sqrt(252) debe estar en un rango razonable para datos tipicos
        result = annualized_volatility(RETURNS_SYMMETRIC)
        daily_std = math.sqrt(
            sum((r - 0.0) ** 2 for r in RETURNS_SYMMETRIC)
            / (len(RETURNS_SYMMETRIC) - 1)
        )
        assert result == pytest.approx(daily_std * math.sqrt(252), rel=1e-6)

    def test_custom_trading_days(self):
        r = annualized_volatility([0.01, -0.01, 0.02, -0.02], trading_days=100)
        r252 = annualized_volatility([0.01, -0.01, 0.02, -0.02], trading_days=252)
        assert r == pytest.approx(r252 * math.sqrt(100) / math.sqrt(252), rel=1e-6)

    def test_raises_with_one_return(self):
        with pytest.raises(ValueError, match="al menos 2"):
            annualized_volatility([0.01])

    def test_raises_with_empty(self):
        with pytest.raises(ValueError):
            annualized_volatility([])


# ---------------------------------------------------------------------------
# historical_var
# ---------------------------------------------------------------------------


class TestHistoricalVar:
    def test_result_is_negative_for_realistic_data(self):
        returns = [-0.05, -0.02, 0.0, 0.01, 0.03, 0.04, 0.02, -0.01, 0.05, 0.03]
        result = historical_var(returns)
        assert result < 0

    def test_worst_loss_bounds_var(self):
        returns = [-0.10, -0.05, 0.0, 0.05, 0.10]
        result = historical_var(returns, confidence=0.95)
        # VaR nunca puede ser peor que la mayor perdida
        assert result >= min(returns)

    def test_confidence_higher_gives_more_extreme_var(self):
        returns = [-0.10, -0.08, -0.05, -0.02, 0.0, 0.03, 0.05, 0.07, 0.09, 0.10]
        var_95 = historical_var(returns, confidence=0.95)
        var_99 = historical_var(returns, confidence=0.99)
        assert var_99 <= var_95  # VaR al 99% es igual o mas negativo que al 95%

    def test_all_positive_returns_var_is_non_negative(self):
        returns = [0.01, 0.02, 0.03, 0.04, 0.05]
        result = historical_var(returns, confidence=0.95)
        assert result >= 0

    def test_raises_with_empty(self):
        with pytest.raises(ValueError, match="vacia"):
            historical_var([])

    def test_raises_with_invalid_confidence(self):
        with pytest.raises(ValueError, match="confidence"):
            historical_var([0.01], confidence=1.5)


# ---------------------------------------------------------------------------
# max_drawdown
# ---------------------------------------------------------------------------


class TestMaxDrawdown:
    def test_simple_drop(self):
        # 100 -> 80: caida del 20 %
        result = max_drawdown([100.0, 80.0])
        assert result == pytest.approx(-0.20)

    def test_drop_after_peak(self):
        # Pico en 120, caida a 80: (80-120)/120 = -1/3
        result = max_drawdown(PRICES_DROP)
        assert result == pytest.approx(-1 / 3, rel=1e-6)

    def test_monotonic_up_no_drawdown(self):
        result = max_drawdown([10.0, 20.0, 30.0, 40.0])
        assert result == pytest.approx(0.0)

    def test_result_is_non_positive(self):
        import random

        random.seed(42)
        prices = [100.0 + random.gauss(0, 5) for _ in range(50)]
        prices = [max(p, 0.1) for p in prices]  # evitar precios negativos
        result = max_drawdown(prices)
        assert result <= 0.0

    def test_single_price_returns_zero(self):
        assert max_drawdown([100.0]) == 0.0

    def test_constant_prices_no_drawdown(self):
        assert max_drawdown([50.0, 50.0, 50.0]) == pytest.approx(0.0)

    def test_known_value_multiple_troughs(self):
        # Precios: 100, 90, 95, 70, 85
        # Picos:   100, 100, 100, 100, 100 (el pico es 100 desde el inicio)
        # Drawdowns: 0, -0.10, -0.05, -0.30, -0.15
        # Max drawdown = -0.30
        result = max_drawdown([100.0, 90.0, 95.0, 70.0, 85.0])
        assert result == pytest.approx(-0.30)


# ---------------------------------------------------------------------------
# mean_return_annualized
# ---------------------------------------------------------------------------


class TestMeanReturnAnnualized:
    def test_zero_mean_returns_zero(self):
        result = mean_return_annualized([-0.05, 0.05, -0.05, 0.05])
        assert result == pytest.approx(0.0)

    def test_positive_mean_positive_result(self):
        result = mean_return_annualized([0.01, 0.02, 0.03])
        assert result > 0

    def test_annualization_factor(self):
        returns = [0.001, 0.002, -0.001, 0.003]
        daily_mean = sum(returns) / len(returns)
        assert mean_return_annualized(returns) == pytest.approx(
            daily_mean * 252, rel=1e-6
        )

    def test_raises_with_empty(self):
        with pytest.raises(ValueError, match="vacia"):
            mean_return_annualized([])


# ---------------------------------------------------------------------------
# Integracion: pipeline completo con datos conocidos
# ---------------------------------------------------------------------------


class TestFullPipeline:
    def test_pipeline_on_constant_up_series(self):
        returns = compute_returns(PRICES_CONSTANT_UP)
        vol = annualized_volatility(returns)
        dd = max_drawdown(PRICES_CONSTANT_UP)
        mean_r = mean_return_annualized(returns)

        assert vol == pytest.approx(0.0)  # subida constante, cero varianza
        assert dd == pytest.approx(0.0)  # sin caida
        assert mean_r == pytest.approx(0.1 * 252)  # 10 % diario anualizado

    def test_pipeline_preserves_sign_convention(self):
        # Drawdown siempre <= 0, VaR siempre <= 0 para perdidas
        returns = compute_returns(PRICES_DROP)
        assert max_drawdown(PRICES_DROP) <= 0
        assert historical_var(returns) <= 0
