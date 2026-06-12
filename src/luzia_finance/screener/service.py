"""Servicio del screener educativo: calcula metricas historicas y aplica un
criterio de ranking sobre un universo estatico. No produce recomendaciones.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Callable

from luzia_finance.analytics.risk_metrics import (
    annualized_volatility,
    compute_returns,
    historical_var,
    max_drawdown,
    mean_return_annualized,
)
from luzia_finance.core.resolver import resolve_ticker
from luzia_finance.market_data.fetcher import get_prices
from luzia_finance.screener.schema import ScreenerEntry, ScreenerResult
from luzia_finance.screener.universes import load_universe

logger = logging.getLogger(__name__)

StepCallback = Callable[[str], None]

VALID_CRITERIA = (
    "historical_return",
    "lowest_volatility",
    "lowest_drawdown",
    "highest_risk_adjusted_return",
    "balanced_score",
    "highest_volume",
)

MAX_TOP_N = 10

_RISK_ADJ_LIMITATION = (
    "Indicador simplificado: no incorpora tasa libre de riesgo y no equivale al "
    "ratio de Sharpe completo."
)
_BALANCED_LIMITATION = (
    "El balanced score es un criterio educativo construido para esta aplicacion. "
    "No es una metrica financiera estandarizada ni una recomendacion."
)
_DISCLAIMER = (
    "Este ranking describe datos historicos de un universo educativo estatico. "
    "No constituye una recomendacion de inversion. Rentabilidades pasadas no "
    "garantizan resultados futuros."
)


class ScreenerError(Exception):
    pass


def _utc_now() -> str:
    return datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _safe_div(a: float | None, b: float | None) -> float | None:
    if a is None or b is None or b == 0:
        return None
    return a / b


def _minmax(values: list[float]) -> Callable[[float], float]:
    lo, hi = min(values), max(values)
    span = hi - lo

    def _norm(x: float) -> float:
        if span == 0:
            return 0.5
        return (x - lo) / span

    return _norm


def _compute_entry(ticker: str, period: str) -> ScreenerEntry:
    info = resolve_ticker(ticker)
    try:
        series = get_prices(ticker, period)
    except Exception as exc:  # noqa: BLE001 - degradar activo individual
        logger.warning("Screener: sin datos para %s: %s", ticker, exc)
        series = None

    if series is None or series.is_empty() or len(series.records) < 3:
        return ScreenerEntry(
            rank=0,
            ticker=info.ticker,
            name=info.name,
            sector=info.sector,
            total_return_pct=None,
            annualized_return_pct=None,
            annualized_volatility_pct=None,
            var_95_pct=None,
            max_drawdown_pct=None,
            average_volume=None,
            risk_adjusted_return=None,
            balanced_score=None,
            data_source="yfinance",
            data_available=False,
            limitations=["Sin datos historicos suficientes."],
        )

    closes = [r.close for r in series.records]
    last_date = series.records[-1].date if series.records else None
    returns = compute_returns(closes)
    total_return = (closes[-1] / closes[0] - 1.0) * 100.0 if closes[0] else None
    try:
        ann_ret = mean_return_annualized(returns) * 100.0
    except ValueError:
        ann_ret = None
    try:
        ann_vol = annualized_volatility(returns) * 100.0
    except ValueError:
        ann_vol = None
    try:
        var_95 = historical_var(returns, 0.95) * 100.0
    except ValueError:
        var_95 = None
    dd = max_drawdown(closes) * 100.0
    volumes = [r.volume for r in series.records if getattr(r, "volume", 0)]
    avg_vol = sum(volumes) / len(volumes) if volumes else None
    rar = _safe_div(ann_ret, ann_vol)

    return ScreenerEntry(
        rank=0,
        ticker=info.ticker,
        name=info.name,
        sector=info.sector,
        total_return_pct=round(total_return, 2) if total_return is not None else None,
        annualized_return_pct=round(ann_ret, 2) if ann_ret is not None else None,
        annualized_volatility_pct=round(ann_vol, 2) if ann_vol is not None else None,
        var_95_pct=round(var_95, 2) if var_95 is not None else None,
        max_drawdown_pct=round(dd, 2),
        average_volume=round(avg_vol, 0) if avg_vol is not None else None,
        risk_adjusted_return=round(rar, 3) if rar is not None else None,
        balanced_score=None,
        data_source=getattr(series, "source", "yfinance"),
        data_available=True,
        last_date=last_date,
        limitations=[_RISK_ADJ_LIMITATION],
    )


def _assign_balanced_scores(entries: list[ScreenerEntry]) -> None:
    usable = [
        e
        for e in entries
        if e.data_available
        and None
        not in (
            e.total_return_pct,
            e.risk_adjusted_return,
            e.annualized_volatility_pct,
            e.max_drawdown_pct,
        )
    ]
    if len(usable) < 2:
        for e in usable:
            e.balanced_score = 0.5
        return

    norm_ret = _minmax([e.total_return_pct for e in usable])  # type: ignore[misc]
    norm_rar = _minmax([e.risk_adjusted_return for e in usable])  # type: ignore[misc]
    norm_vol = _minmax([e.annualized_volatility_pct for e in usable])  # type: ignore[misc]
    norm_dd = _minmax([abs(e.max_drawdown_pct) for e in usable])  # type: ignore[misc]

    for e in usable:
        nr = norm_ret(e.total_return_pct)  # type: ignore[arg-type]
        nrar = norm_rar(e.risk_adjusted_return)  # type: ignore[arg-type]
        inv_vol = 1.0 - norm_vol(e.annualized_volatility_pct)  # type: ignore[arg-type]
        inv_dd = 1.0 - norm_dd(abs(e.max_drawdown_pct))  # type: ignore[arg-type]
        e.balanced_score = round(
            0.35 * nr + 0.25 * nrar + 0.20 * inv_vol + 0.20 * inv_dd, 4
        )
        if _BALANCED_LIMITATION not in e.limitations:
            e.limitations.append(_BALANCED_LIMITATION)


_SORT_KEYS = {
    "historical_return": (lambda e: e.total_return_pct, True),
    "lowest_volatility": (lambda e: e.annualized_volatility_pct, False),
    "lowest_drawdown": (lambda e: e.max_drawdown_pct, True),
    "highest_risk_adjusted_return": (lambda e: e.risk_adjusted_return, True),
    "balanced_score": (lambda e: e.balanced_score, True),
    "highest_volume": (lambda e: e.average_volume, True),
}


def _consolidate_data_date(entries: list[ScreenerEntry]) -> tuple[str, str | None]:
    """Consolida la fecha de los datos del ranking.

    Devuelve (data_date, limitacion). Si todas las entradas comparten la misma
    ultima fecha, se usa esa fecha comun. Si difieren, se usa la mas reciente
    disponible y se anade una limitacion. Si no hay fechas, se deja vacio con
    limitacion visible.
    """
    dates = sorted({e.last_date for e in entries if e.last_date})
    if not dates:
        return "", ("No se ha podido determinar la fecha de los datos del ranking.")
    if len(dates) == 1:
        return dates[0], None
    most_recent = dates[-1]
    return most_recent, (
        "Las fechas de cierre de los activos no coinciden; se muestra la mas "
        f"reciente disponible ({most_recent}). El rango por activo puede variar."
    )


def screen_assets(
    universe: str,
    period: str = "1y",
    criterion: str = "historical_return",
    top_n: int = 5,
    on_step: StepCallback | None = None,
) -> ScreenerResult:
    """Ejecuta el screener educativo. Lanza ScreenerError ante entradas invalidas."""

    def _step(msg: str) -> None:
        logger.info(msg)
        if on_step is not None:
            on_step(msg)

    if criterion not in VALID_CRITERIA:
        raise ScreenerError(f"Criterio no soportado: {criterion}")
    top_n = max(1, min(int(top_n), MAX_TOP_N))

    _step("Cargando universo educativo...")
    uni = load_universe(universe)

    _step("Consultando historicos...")
    _step("Calculando metricas...")
    entries = [_compute_entry(t, period) for t in uni.tickers]

    _step("Excluyendo activos sin datos suficientes...")
    valid = [e for e in entries if e.data_available]
    excluded = [e.ticker for e in entries if not e.data_available]
    if len(valid) < 1:
        raise ScreenerError(
            "No hay activos con datos historicos suficientes en este universo."
        )

    if criterion == "balanced_score":
        _assign_balanced_scores(valid)

    _step("Aplicando criterio de ranking...")
    key_fn, reverse = _SORT_KEYS[criterion]
    rankable = [e for e in valid if key_fn(e) is not None]
    rankable.sort(key=lambda e: key_fn(e), reverse=reverse)

    top = rankable[:top_n]
    for i, e in enumerate(top, start=1):
        e.rank = i

    _step("Generando visualizacion...")
    _step("Revisando limitaciones...")
    limitations = [_DISCLAIMER, uni.limitation]
    if criterion == "balanced_score":
        limitations.append(_BALANCED_LIMITATION)
    if criterion == "highest_risk_adjusted_return":
        limitations.append(_RISK_ADJ_LIMITATION)

    data_date, data_date_limitation = _consolidate_data_date(top or valid)
    if data_date_limitation:
        limitations.append(data_date_limitation)

    _step("Screener completado.")
    return ScreenerResult(
        universe_id=uni.id,
        universe_name=uni.name,
        universe_description=uni.description,
        universe_updated_at=uni.updated_at,
        universe_limitation=uni.limitation,
        requested_period=period,
        criterion=criterion,
        top_n=top_n,
        entries=top,
        excluded=excluded,
        generated_at=_utc_now(),
        data_date=data_date,
        limitations=limitations,
    )
