import hashlib
import logging
from dataclasses import dataclass

from luzia_finance.analytics import risk_metrics as rm

logger = logging.getLogger(__name__)

_PERIODS_TO_DAYS: dict[str, int] = {
    "1m": 21,
    "3m": 63,
    "6m": 126,
    "1y": 252,
    "2y": 504,
    "5y": 1260,
}


@dataclass
class RiskMetrics:
    volatility_annualized: float
    var_95_hist: float
    max_drawdown: float
    mean_return_annualized: float
    n_periods: int
    simulated: bool = True
    note: str = "Datos simulados. No usar para toma de decisiones reales."


def metrics_from_series(series) -> RiskMetrics:
    """Calcula metricas reales a partir de una PriceSeries."""
    closes = series.closes()
    returns = rm.compute_returns(closes)

    if len(returns) < 2:
        raise ValueError(
            f"Serie demasiado corta para calcular metricas: "
            f"{len(closes)} precios, {len(returns)} retornos."
        )

    metrics = RiskMetrics(
        volatility_annualized=round(rm.annualized_volatility(returns), 6),
        var_95_hist=round(rm.historical_var(returns), 6),
        max_drawdown=round(rm.max_drawdown(closes), 6),
        mean_return_annualized=round(rm.mean_return_annualized(returns), 6),
        n_periods=len(closes),
        simulated=False,
        note="Metricas calculadas a partir de precios historicos de mercado.",
    )
    logger.info(
        "Real metrics for %s/%s: vol=%.4f var=%.4f drawdown=%.4f",
        series.ticker,
        series.period,
        metrics.volatility_annualized,
        metrics.var_95_hist,
        metrics.max_drawdown,
    )
    return metrics


def _deterministic_seed(ticker: str) -> float:
    digest = int(hashlib.md5(ticker.encode()).hexdigest(), 16)
    return (digest % 10_000) / 10_000.0


def simulate_metrics(ticker: str, period: str) -> RiskMetrics:
    seed = _deterministic_seed(ticker)
    vol = round(0.15 + seed * 0.35, 4)
    mean_ret = round(-0.05 + seed * 0.25, 4)
    var = round(-(vol / 16) * 1.65, 4)
    drawdown = round(-(0.10 + seed * 0.40), 4)
    n = _PERIODS_TO_DAYS.get(period, 252)

    metrics = RiskMetrics(
        volatility_annualized=vol,
        var_95_hist=var,
        max_drawdown=drawdown,
        mean_return_annualized=mean_ret,
        n_periods=n,
    )
    logger.info(
        "Simulated metrics for %s/%s: vol=%.2f var=%.4f drawdown=%.2f",
        ticker,
        period,
        vol,
        var,
        drawdown,
    )
    return metrics
