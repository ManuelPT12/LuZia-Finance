import logging
from datetime import datetime, timezone
from pathlib import Path

from luzia_finance.analytics.charts import _CHART_LABELS
from luzia_finance.analytics.metrics import RiskMetrics
from luzia_finance.config import REPORTS_DIR
from luzia_finance.core.resolver import AssetInfo, DataStatus
from luzia_finance.rag.schema import RetrievedFragment

logger = logging.getLogger(__name__)

_CONFIDENCE_BY_STATUS = {
    DataStatus.FULL: "Medio",
    DataStatus.LIMITED: "Bajo",
    DataStatus.UNKNOWN: "Bajo",
}

_TEMPLATE = """\
# LuzIA Finance — Informe de analisis

**Activo:** {ticker} — {name}
**Sector:** {sector}
**Periodo analizado:** {period}
**Pregunta:** {question}
**Generado:** {timestamp} UTC
**Estado de datos:** {status}

---

## Resumen ejecutivo

Analisis preliminar de {name} ({ticker}) para el periodo {period}.
{data_warning}
Este informe no constituye una recomendacion de inversion ni una prediccion de precio.

---

## Metricas de riesgo

| Metrica | Valor |
|---|---|
| Volatilidad anualizada | {vol:.2%} |
| VaR historico 95 % (diario) | {var:.2%} |
| Drawdown maximo | {drawdown:.2%} |
| Retorno medio anualizado | {mean_ret:.2%} |
| Dias de mercado analizados | {n_periods} |

---
{analisis_narrativo_section}{evidencias_section}
## Riesgos identificados

- Nivel de volatilidad: **{risk_level}** ({vol:.2%} anualizada).
- El drawdown maximo registrado es de {drawdown:.2%}, indicando la mayor caida historica en el periodo.
- En condiciones normales de mercado, la perdida diaria maxima esperada al 95 % es de {var:.2%}.

---

## Incertidumbres y limitaciones

- {sim_note}
- {doc_note}
- No se incluyen datos fundamentales ni indicadores macroeconomicos.
- El analisis no contempla eventos extraordinarios, cambios regulatorios ni riesgos geopoliticos.
- Las metricas de riesgo son estimaciones historicas y no garantizan comportamiento futuro.

---

## Nivel de confianza

**{confidence}** — {confidence_reason}

---
{graficos_section}
*LuzIA Finance — MVP TFM. Informe generado automaticamente. No constituye asesoramiento financiero.*
"""


def _risk_level(vol: float) -> str:
    if vol < 0.20:
        return "bajo"
    if vol < 0.35:
        return "moderado"
    return "alto"


def _evidencias_section(fragments: list[RetrievedFragment]) -> str:
    if not fragments:
        return ""
    lines = [
        f"## Evidencias documentales\n\n"
        f"Se han recuperado {len(fragments)} fragmentos de la base documental local:\n"
    ]
    for f in fragments:
        lines.append(
            f"\n---\n"
            f"**Fuente:** `{f.fuente}` | Empresa: {f.empresa} | "
            f"Fecha: {f.fecha} | Tipo: {f.tipo_documento} | Relevancia: {f.score:.2f}\n\n"
            f"> {f.content[:400]}{'...' if len(f.content) > 400 else ''}"
        )
    lines.append("\n\n---\n")
    return "".join(lines)


def _analisis_narrativo_section(text: str) -> str:
    if not text:
        return ""
    return f"\n## Analisis narrativo\n\n{text}\n\n---\n"


def _graficos_section(chart_paths: dict[str, Path]) -> str:
    if not chart_paths:
        return ""
    from luzia_finance.config import BASE_DIR

    lines = []
    for name, path in chart_paths.items():
        try:
            rel = path.relative_to(BASE_DIR).as_posix()
        except ValueError:
            rel = path.name
        lines.append(f"- {_CHART_LABELS.get(name, name)}: `{rel}`")
    return "\n## Graficos\n\n" + "\n".join(lines) + "\n\n---\n"


def build_report(
    asset: AssetInfo,
    metrics: RiskMetrics,
    question: str,
    period: str,
    chart_paths: dict[str, Path] | None = None,
    fragments: list[RetrievedFragment] | None = None,
    llm_narrative: str = "",
) -> Path:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_id = f"{asset.ticker}__{period}__{timestamp}"
    run_dir = REPORTS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    data_warning = (
        "**Aviso:** el activo no se ha identificado en las fuentes disponibles. "
        "Los datos son simulados a partir del ticker introducido.\n"
        if asset.status == DataStatus.UNKNOWN
        else ""
    )
    frags = fragments or []
    sim_note = (
        metrics.note if metrics.simulated else "Datos obtenidos de fuentes de mercado."
    )
    doc_note = (
        f"Se han utilizado {len(frags)} fragmentos documentales citados en la seccion de Evidencias."
        if frags
        else "No se han encontrado documentos financieros locales para este activo."
    )
    confidence = _CONFIDENCE_BY_STATUS[asset.status]
    has_docs = bool(frags)
    confidence_reason = (
        "datos simulados" if metrics.simulated else "datos de mercado reales"
    ) + (", con evidencias documentales" if has_docs else ", sin fuentes documentales")

    content = _TEMPLATE.format(
        ticker=asset.ticker,
        name=asset.name,
        sector=asset.sector,
        period=period,
        question=question,
        timestamp=timestamp,
        status=asset.status.value,
        vol=metrics.volatility_annualized,
        var=metrics.var_95_hist,
        drawdown=metrics.max_drawdown,
        mean_ret=metrics.mean_return_annualized,
        n_periods=metrics.n_periods,
        risk_level=_risk_level(metrics.volatility_annualized),
        data_warning=data_warning,
        sim_note=sim_note,
        doc_note=doc_note,
        confidence=confidence,
        confidence_reason=confidence_reason,
        analisis_narrativo_section=_analisis_narrativo_section(llm_narrative),
        evidencias_section=_evidencias_section(frags),
        graficos_section=_graficos_section(chart_paths or {}),
    )

    report_path = run_dir / "report.md"
    report_path.write_text(content, encoding="utf-8")
    logger.info("Report saved: %s", report_path)
    return report_path
