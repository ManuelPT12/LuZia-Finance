import logging
from datetime import datetime, timezone

from luzia_finance.analytics.risk_metrics import (
    annualized_volatility,
    compute_returns,
    historical_var,
    mean_return_annualized,
)
from luzia_finance.comparison.schema import AssetComparison, ComparisonResult
from luzia_finance.core.resolver import resolve_ticker
from luzia_finance.market_data.fetcher import get_prices

logger = logging.getLogger(__name__)

MIN_SESSIONS = 5
WARN_SESSIONS = 20
MAX_ASSETS = 4

# El periodo se considera ajustado si el historico comun cubre menos de este
# porcentaje del periodo solicitado Y la brecha absoluta supera _ADJUST_MIN_GAP_DAYS
# (evita falsos positivos por el desfase sesiones/dias naturales en periodos cortos).
_ADJUST_THRESHOLD = 0.85
_ADJUST_MIN_GAP_DAYS = 45


class ComparisonError(Exception):
    pass


_METRIC_DISCLAIMER = (
    "El ranking describe resultados históricos y no constituye una recomendación "
    "de inversión."
)

_PERIOD_LABELS = {
    "1m": "el último mes",
    "3m": "los últimos 3 meses",
    "6m": "los últimos 6 meses",
    "1y": "el último año",
    "2y": "los últimos 2 años",
    "3y": "los últimos 3 años",
    "5y": "los últimos 5 años",
    "10y": "los últimos 10 años",
    "max": "todo el histórico disponible",
}


def _period_phrase(result: ComparisonResult) -> str:
    code = result.effective_period or result.requested_period or result.period
    if code in _PERIOD_LABELS:
        return _PERIOD_LABELS[code]
    if code and code[:-1].isdigit():
        n, unit = code[:-1], code[-1]
        return f"los últimos {n} {'años' if unit == 'y' else 'meses'}"
    return "el periodo analizado"


def _risk_adjusted(a: AssetComparison) -> float:
    vol = a.annualized_volatility_pct
    if not vol:
        return 0.0
    return a.annualized_return_pct / vol


def _fmt_pct(value: float, signed: bool = False) -> str:
    sign = "+" if signed and value >= 0 else ""
    return f"{sign}{value:.2f}".replace(".", ",") + " %"


# (descripcion, accessor, descendente, formato, etiqueta de metrica)
_METRIC_CONFIG = {
    "return": (
        "la mayor rentabilidad acumulada",
        lambda a: a.total_return_pct,
        True,
        "pct_signed",
        "rentabilidad acumulada",
    ),
    "volatility": (
        "la mayor volatilidad anualizada",
        lambda a: a.annualized_volatility_pct,
        True,
        "pct",
        "volatilidad anualizada",
    ),
    "low_volatility": (
        "la menor volatilidad anualizada (menor riesgo)",
        lambda a: a.annualized_volatility_pct,
        False,
        "pct",
        "volatilidad anualizada",
    ),
    "drawdown": (
        "la mayor caída (drawdown máximo)",
        lambda a: a.max_drawdown_pct,
        False,
        "pct",
        "drawdown máximo",
    ),
    "var": (
        "el VaR diario 95% más adverso",
        lambda a: a.var_95_daily_pct,
        False,
        "pct",
        "VaR 95% diario",
    ),
    "risk_adjusted": (
        "el mejor retorno ajustado al riesgo",
        _risk_adjusted,
        True,
        "ratio",
        "retorno ajustado al riesgo",
    ),
}


def summarize_metric(result: ComparisonResult, metric: str) -> str:
    """Responde a una pregunta de ranking con respuesta directa, ranking y descargo.

    No inventa cifras: usa exclusivamente los valores del ComparisonResult activo.
    `metric` en {'return', 'volatility', 'low_volatility', 'drawdown', 'var',
    'risk_adjusted'}.
    """
    assets = result.assets
    if not assets:
        return "No hay una comparación activa con datos para responder."

    config = _METRIC_CONFIG.get(metric)
    if config is None:
        return "No reconozco esa métrica para la comparación activa."
    desc, accessor, descending, fmt, metric_label = config

    ranked = sorted(assets, key=accessor, reverse=descending)
    winner = ranked[0]
    period_phrase = _period_phrase(result)

    def _value(a: AssetComparison) -> str:
        v = accessor(a)
        if fmt == "pct_signed":
            return _fmt_pct(v, signed=True)
        if fmt == "pct":
            return _fmt_pct(v)
        return f"{v:.2f}".replace(".", ",")

    lines = [
        f"Durante {period_phrase}, {winner.ticker} ({winner.name}) presenta {desc} "
        f"de los activos analizados: {_value(winner)}.",
        "",
        f"Comparación ({metric_label}):",
    ]
    for i, a in enumerate(ranked, start=1):
        lines.append(f"{i}. {a.ticker}: {_value(a)}")
    lines.append("")
    lines.append(_METRIC_DISCLAIMER)
    return "\n".join(lines)


def _to_base100(closes: list[float]) -> list[float]:
    if not closes or closes[0] == 0:
        return closes[:]
    base = closes[0]
    return [c / base * 100.0 for c in closes]


def _max_drawdown_pct(closes: list[float]) -> float:
    """Maxima caida pico-a-valle. Devuelve valor negativo en pct del pico."""
    if len(closes) < 2:
        return 0.0
    peak = closes[0]
    max_dd = 0.0
    for c in closes[1:]:
        if c > peak:
            peak = c
        dd = (c - peak) / peak
        if dd < max_dd:
            max_dd = dd
    return round(max_dd * 100.0, 2)


def _period_to_days(period: str) -> int | None:
    """Convierte un codigo de periodo a dias calendario aproximados.

    Devuelve None para 'max' (sin limite superior).
    """
    if period == "max":
        return None
    unit = period[-1]
    try:
        n = int(period[:-1])
    except ValueError:
        return None
    if unit == "y":
        return n * 365
    if unit == "m":
        return n * 30
    return None


def _span_to_period_label(days: int) -> str:
    """Etiqueta de periodo aproximada a partir de un numero de dias."""
    if days >= 360:
        years = round(days / 365)
        return f"{max(1, years)}y"
    months = max(1, round(days / 30))
    return f"{months}m"


def run_comparison(
    tickers: list[str],
    period: str = "1y",
    chart_types: list[str] | None = None,
) -> ComparisonResult:
    if len(tickers) < 2:
        raise ComparisonError("Se necesitan al menos 2 activos para comparar.")
    if len(tickers) > MAX_ASSETS:
        raise ComparisonError(
            f"El comparador admite un maximo de {MAX_ASSETS} activos. "
            f"Se han indicado {len(tickers)}."
        )

    requested_period = period
    series_map: dict[str, object] = {}
    skipped: list[str] = []
    for ticker in tickers:
        try:
            series = get_prices(ticker, period)
        except Exception as exc:  # noqa: BLE001 - degradar activo individual
            logger.warning("No se pudo obtener %s: %s", ticker, exc)
            series = None
        if series is None or series.is_empty():
            skipped.append(ticker)
            continue
        series_map[ticker] = series

    if len(series_map) < 2:
        raise ComparisonError(
            "No hay datos suficientes para comparar al menos 2 activos. "
            f"Sin datos: {', '.join(skipped) if skipped else 'ninguno'}."
        )

    date_sets = [set(s.dates()) for s in series_map.values()]
    common_dates = sorted(date_sets[0].intersection(*date_sets[1:]))

    sessions = len(common_dates)
    if sessions < MIN_SESSIONS:
        raise ComparisonError(
            f"Solo hay {sessions} sesiones comunes en el periodo {period}. "
            f"Se necesitan al menos {MIN_SESSIONS}."
        )

    common_start = common_dates[0]
    common_end = common_dates[-1]

    warning: str | None = None
    if sessions < WARN_SESSIONS:
        warning = (
            f"Solo hay {sessions} sesiones de mercado comunes. "
            f"Las metricas pueden ser poco representativas."
        )
    if skipped:
        skip_msg = (
            f"Sin datos disponibles para: {', '.join(skipped)}. "
            f"La comparacion usa los {len(series_map)} activos restantes."
        )
        warning = f"{warning} {skip_msg}".strip() if warning else skip_msg

    # Ajuste de periodo: comparar el span solicitado con el efectivamente cubierto.
    period_adjusted = False
    period_warning: str | None = None
    effective_period = requested_period
    requested_days = _period_to_days(requested_period)
    if requested_days is not None:
        start_dt = datetime.strptime(common_start, "%Y-%m-%d")
        end_dt = datetime.strptime(common_end, "%Y-%m-%d")
        effective_days = (end_dt - start_dt).days
        gap = requested_days - effective_days
        if (
            effective_days < requested_days * _ADJUST_THRESHOLD
            and gap > _ADJUST_MIN_GAP_DAYS
        ):
            period_adjusted = True
            effective_period = _span_to_period_label(effective_days)
            period_warning = (
                f"No existe historico comun completo para el periodo solicitado "
                f"({requested_period}). Se utiliza el historico disponible desde "
                f"{common_start} hasta {common_end}."
            )

    assets: list[AssetComparison] = []
    for ticker, series in series_map.items():
        asset_info = resolve_ticker(ticker)
        date_to_close = {r.date: r.close for r in series.records}
        raw_closes = [date_to_close[d] for d in common_dates]

        base100 = _to_base100(raw_closes)
        total_return = round(base100[-1] - 100.0, 2)

        returns = compute_returns(raw_closes)
        try:
            vol_pct = round(annualized_volatility(returns) * 100.0, 2)
        except ValueError:
            vol_pct = 0.0
        try:
            ann_return_pct = round(mean_return_annualized(returns) * 100.0, 2)
        except ValueError:
            ann_return_pct = 0.0
        try:
            var_pct = round(historical_var(returns, 0.95) * 100.0, 2)
        except ValueError:
            var_pct = 0.0

        dd_pct = _max_drawdown_pct(raw_closes)

        assets.append(
            AssetComparison(
                ticker=ticker,
                name=asset_info.name,
                dates=common_dates,
                closes_base100=base100,
                total_return_pct=total_return,
                annualized_volatility_pct=vol_pct,
                max_drawdown_pct=dd_pct,
                annualized_return_pct=ann_return_pct,
                var_95_daily_pct=var_pct,
            )
        )

    data_source = getattr(next(iter(series_map.values())), "source", "yfinance")

    return ComparisonResult(
        assets=assets,
        period=requested_period,
        sessions_count=sessions,
        warning=warning,
        generated_at=datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        requested_period=requested_period,
        effective_period=effective_period,
        common_start_date=common_start,
        common_end_date=common_end,
        available_sessions=sessions,
        period_adjusted=period_adjusted,
        period_warning=period_warning,
        data_source=data_source,
        chart_types=list(chart_types) if chart_types else [],
        skipped_tickers=skipped,
    )
