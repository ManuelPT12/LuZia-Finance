"""Generacion determinista de respuestas de riesgo.

Construye el texto de riesgos a partir de metricas ya calculadas (volatilidad, VaR,
drawdown) y de la categoria del activo. No llama al LLM ni inventa hechos concretos
de la empresa: cada afirmacion se ancla en una metrica historica o en la categoria
documental del activo. Separa hechos, lectura y limitaciones.
"""

from __future__ import annotations

from luzia_finance.analytics.metrics import RiskMetrics
from luzia_finance.catalog.descriptor import describe_asset
from luzia_finance.comparison.schema import ComparisonResult
from luzia_finance.ui.common import period_label

_DISCLAIMER = (
    "Este contenido es informativo y no constituye asesoramiento financiero. "
    "Describe riesgos observados en datos históricos; no anticipa el comportamiento "
    "futuro."
)


def _fmt_pct(fraction: float, *, signed: bool = False) -> str:
    value = fraction * 100
    text = f"{value:.2f}".replace(".", ",")
    if signed and value > 0:
        return f"+{text}%"
    return f"{text}%"


def _volatility_label(vol_pct: float) -> str:
    if vol_pct < 20:
        return "baja"
    if vol_pct < 35:
        return "moderada"
    if vol_pct < 50:
        return "elevada"
    return "muy elevada"


def summarize_risks_single(
    ticker: str,
    name: str,
    metrics: RiskMetrics,
    period: str,
    *,
    has_sec: bool = False,
) -> str:
    """Texto de riesgos de un activo, anclado en sus metricas historicas."""
    vol_pct = metrics.volatility_annualized * 100
    label = _volatility_label(vol_pct)
    descriptor = describe_asset(ticker)
    lines = [f"**Riesgos principales de {name} ({ticker})**", ""]

    lines.append(
        f"1. **Volatilidad {label}**: la volatilidad anualizada observada es "
        f"{_fmt_pct(metrics.volatility_annualized)}. Una volatilidad {label} implica "
        "oscilaciones de precio que pueden generar pérdidas temporales relevantes."
    )
    lines.append(
        "2. **Caída máxima (drawdown)**: en el periodo analizado la caída máxima "
        f"desde un máximo fue de {_fmt_pct(metrics.max_drawdown)}. Refleja la peor "
        "racha histórica soportada por quien mantuvo la posición."
    )
    lines.append(
        f"3. **Riesgo de cola (VaR 95%)**: el VaR histórico diario al 95% es "
        f"{_fmt_pct(metrics.var_95_hist)}. En un día adverso típico la pérdida podría "
        "alcanzar ese orden de magnitud."
    )
    categoria = descriptor.category.lower()
    cat_phrase = (
        f"como {categoria}, "
        if categoria != "sin clasificar"
        else "por su naturaleza, "
    )
    lines.append(
        "4. **Riesgo de categoría**: "
        f"{cat_phrase}está expuesto a los factores propios de su tipo de activo "
        "(competencia, ciclo económico, demanda, regulación o precio del subyacente)."
    )
    if metrics.simulated:
        lines.append(
            "5. **Calidad de los datos**: las métricas son simuladas porque el activo "
            "no se identificó en las fuentes; úsalas solo como orientación."
        )

    lines.append("")
    lines.append(f"Datos históricos analizados: {period_label(period)}.")
    fuentes = "métricas calculadas sobre precios históricos (yfinance)"
    if has_sec:
        fuentes += " y evidencias documentales SEC EDGAR disponibles en el panel"
    lines.append(f"Fuentes: {fuentes}.")
    lines.append(_DISCLAIMER)
    return "\n".join(lines)


def summarize_metric_comparison(result: ComparisonResult, metric_type: str) -> str:
    """Respuesta directa sobre una metrica concreta de la comparacion activa.

    metric_type: "volatility" | "return" | "drawdown"
    """
    period_str = result.requested_period or result.period
    lines: list[str] = []

    if metric_type == "return":
        assets_sorted = sorted(
            result.assets, key=lambda a: a.total_return_pct, reverse=True
        )
        winner = assets_sorted[0]
        lines.append(
            f"Durante el periodo analizado ({period_label(period_str)}), "
            f"**{winner.name} ({winner.ticker})** obtuvo mayor rentabilidad acumulada: "
            f"{winner.total_return_pct:+.2f} %."
        )
        lines.append("")
        lines.append("Comparación:")
        for i, a in enumerate(assets_sorted, 1):
            lines.append(f"{i}. **{a.name} ({a.ticker})**: {a.total_return_pct:+.2f} %")

    elif metric_type == "drawdown":
        assets_sorted = sorted(result.assets, key=lambda a: a.max_drawdown_pct)
        worst = assets_sorted[0]
        lines.append(
            f"Durante el periodo analizado ({period_label(period_str)}), "
            f"**{worst.name} ({worst.ticker})** registró la mayor caída máxima "
            f"(peor drawdown): {worst.max_drawdown_pct:.2f} %."
        )
        lines.append("")
        lines.append("Comparación:")
        for i, a in enumerate(assets_sorted, 1):
            lines.append(f"{i}. **{a.name} ({a.ticker})**: {a.max_drawdown_pct:.2f} %")

    else:  # volatility (default)
        assets_sorted = sorted(
            result.assets, key=lambda a: a.annualized_volatility_pct, reverse=True
        )
        winner = assets_sorted[0]
        vol_str = f"{winner.annualized_volatility_pct:.2f} %"
        lines.append(
            f"Durante el periodo analizado ({period_label(period_str)}), "
            f"**{winner.name} ({winner.ticker})** presentó mayor volatilidad "
            f"anualizada: {vol_str}."
        )
        lines.append("")
        lines.append("Comparación:")
        for i, a in enumerate(assets_sorted, 1):
            lines.append(
                f"{i}. **{a.name} ({a.ticker})**: {a.annualized_volatility_pct:.2f} %"
            )

    lines.append("")
    lines.append(
        "Esta comparación describe datos históricos y no constituye "
        "asesoramiento financiero."
    )
    return "\n".join(lines)


def summarize_risks_comparison(result: ComparisonResult) -> str:
    """Texto comparativo de riesgos entre los activos de una comparacion."""
    period = result.requested_period or result.period
    names = [f"{a.name}" for a in result.assets]
    title = " y ".join(names) if len(names) <= 2 else ", ".join(names)
    lines = [f"**Comparación de riesgos: {title}**", ""]

    for asset in result.assets:
        label = _volatility_label(asset.annualized_volatility_pct)
        lines.append(f"**{asset.name} ({asset.ticker})**")
        lines.append(
            f"- Volatilidad anualizada {label}: "
            f"{asset.annualized_volatility_pct:.2f}".replace(".", ",")
            + "%"
        )
        lines.append(
            f"- Caída máxima: {asset.max_drawdown_pct:.2f}".replace(".", ",") + "%"
        )
        if asset.var_95_daily_pct:
            lines.append(
                f"- VaR 95% diario: {asset.var_95_daily_pct:.2f}".replace(".", ",")
                + "%"
            )
        lines.append("")

    # Diferencias principales: mayor volatilidad y mayor caída.
    most_volatile = max(result.assets, key=lambda a: a.annualized_volatility_pct)
    deepest_drawdown = min(result.assets, key=lambda a: a.max_drawdown_pct)
    lines.append("**Diferencias principales**")
    lines.append(
        f"- Mayor volatilidad histórica: {most_volatile.name} ({most_volatile.ticker})."
    )
    lines.append(
        f"- Mayor caída máxima: {deepest_drawdown.name} ({deepest_drawdown.ticker})."
    )
    lines.append("")
    lines.append(f"Periodo analizado: {period_label(period)}.")
    lines.append("Fuentes: métricas calculadas sobre precios históricos (yfinance).")
    lines.append(_DISCLAIMER)
    return "\n".join(lines)
