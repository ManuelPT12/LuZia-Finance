"""Generacion de graficos de precios, retornos y drawdown."""

import logging
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402

from luzia_finance.analytics.risk_metrics import compute_returns

logger = logging.getLogger(__name__)

_FIG_SIZE = (10, 4)
_DPI = 100
_CHART_LABELS: dict[str, str] = {
    "price": "Evolucion del precio",
    "returns": "Retornos diarios",
    "drawdown": "Drawdown",
}


def _sparse_xticks(ax, labels: list[str], max_ticks: int = 8) -> None:
    n = len(labels)
    step = max(1, n // max_ticks)
    positions = list(range(0, n, step))
    ax.set_xticks(positions)
    ax.set_xticklabels(
        [labels[i] for i in positions], rotation=45, ha="right", fontsize=8
    )


def _drawdown_series(closes: list[float]) -> list[float]:
    peak = closes[0]
    result = []
    for price in closes:
        if price > peak:
            peak = price
        dd = (price - peak) / peak if peak > 0 else 0.0
        result.append(dd)
    return result


def plot_price_series(
    dates: list[str], closes: list[float], ticker: str, output_dir: Path
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=_FIG_SIZE)
    ax.plot(range(len(closes)), closes, linewidth=1.2, color="#1f77b4")
    ax.set_title(f"{ticker} — Evolucion del precio")
    ax.set_xlabel("Fecha")
    ax.set_ylabel("Precio (cierre)")
    _sparse_xticks(ax, dates)
    fig.tight_layout()
    path = output_dir / "price_series.png"
    fig.savefig(path, dpi=_DPI)
    plt.close(fig)
    logger.info("Chart saved: %s", path)
    return path


def plot_daily_returns(
    dates: list[str], returns: list[float], ticker: str, output_dir: Path
) -> Path:
    """dates y returns deben tener la misma longitud."""
    output_dir.mkdir(parents=True, exist_ok=True)
    n = len(returns)
    colors = ["#d62728" if r < 0 else "#2ca02c" for r in returns]
    fig, ax = plt.subplots(figsize=_FIG_SIZE)
    ax.bar(range(n), returns, color=colors, width=1.0)
    ax.axhline(0, color="black", linewidth=0.5)
    ax.set_title(f"{ticker} — Retornos diarios")
    ax.set_xlabel("Fecha")
    ax.set_ylabel("Retorno")
    _sparse_xticks(ax, dates)
    fig.tight_layout()
    path = output_dir / "daily_returns.png"
    fig.savefig(path, dpi=_DPI)
    plt.close(fig)
    logger.info("Chart saved: %s", path)
    return path


def plot_drawdown(
    dates: list[str], closes: list[float], ticker: str, output_dir: Path
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    dd_series = _drawdown_series(closes)
    n = len(dd_series)
    fig, ax = plt.subplots(figsize=_FIG_SIZE)
    ax.fill_between(range(n), dd_series, 0, alpha=0.4, color="#d62728")
    ax.plot(range(n), dd_series, linewidth=0.8, color="#d62728")
    ax.set_title(f"{ticker} — Drawdown")
    ax.set_xlabel("Fecha")
    ax.set_ylabel("Drawdown")
    _sparse_xticks(ax, dates)
    fig.tight_layout()
    path = output_dir / "drawdown.png"
    fig.savefig(path, dpi=_DPI)
    plt.close(fig)
    logger.info("Chart saved: %s", path)
    return path


def generate_charts(series, output_dir: Path) -> dict[str, Path]:
    """Genera los tres graficos para una PriceSeries."""
    dates = series.dates()
    closes = series.closes()
    returns = compute_returns(closes)
    ticker = series.ticker

    charts: dict[str, Path] = {}
    try:
        charts["price"] = plot_price_series(dates, closes, ticker, output_dir)
        if len(returns) >= 2:
            charts["returns"] = plot_daily_returns(
                dates[1:], returns, ticker, output_dir
            )
        charts["drawdown"] = plot_drawdown(dates, closes, ticker, output_dir)
    except Exception as exc:
        logger.warning("Error generando graficos: %s", exc)
    return charts
