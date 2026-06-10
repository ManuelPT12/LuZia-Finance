"""Construccion de prompts. Sin logica financiera — solo ensamblado de contexto."""

from pathlib import Path

from luzia_finance.analytics.metrics import RiskMetrics
from luzia_finance.core.resolver import AssetInfo
from luzia_finance.rag.schema import RetrievedFragment

_SYSTEM = """\
Eres un redactor de informes financieros para un proyecto academico (TFM universitario).

REGLAS ABSOLUTAS — debes cumplirlas sin excepcion:
1. Usa SOLO la informacion del contexto que recibes. Nada de conocimiento externo.
2. No calcules, estimes ni modifiques ningun valor numerico. Copia los datos exactamente.
3. No recomiendes comprar, vender, mantener ni operar con ningun activo.
4. No des asesoramiento financiero de ningun tipo.
5. Cuando uses informacion de un fragmento documental, cita su fuente entre parentesis: (Fuente: nombre_archivo).
6. Si algun dato no esta disponible, escribe literalmente: "Dato no disponible en la base local".
7. Incluye siempre incertidumbres y limitaciones del analisis.
8. No uses emojis.
9. No incluyas bloques <think> ni razonamiento interno en tu respuesta.
10. Responde en espanol. Escribe entre 350 y 550 palabras.\
"""


def build_system_prompt() -> str:
    return _SYSTEM


def build_user_prompt(
    asset: AssetInfo,
    metrics: RiskMetrics,
    fragments: list[RetrievedFragment],
    chart_paths: dict[str, Path],
    question: str,
    period: str,
) -> str:
    lines: list[str] = []

    lines += [
        "=== ACTIVO ===",
        f"Ticker: {asset.ticker}",
        f"Nombre: {asset.name}",
        f"Sector: {asset.sector}",
        f"Periodo analizado: {period}",
        "",
        "=== PREGUNTA DEL USUARIO ===",
        question,
        "",
        "=== METRICAS CALCULADAS ===",
        "(No calcules ni estimes ningun valor adicional. Usa estos datos tal cual.)",
        f"- Volatilidad anualizada: {metrics.volatility_annualized:.2%}",
        f"- VaR historico 95 % (diario): {metrics.var_95_hist:.2%}",
        f"- Drawdown maximo: {metrics.max_drawdown:.2%}",
        f"- Retorno medio anualizado: {metrics.mean_return_annualized:.2%}",
        f"- Dias de mercado analizados: {metrics.n_periods}",
        f"- Origen de datos: {'simulados' if metrics.simulated else 'mercado real'}",
        "",
    ]

    lines.append("=== FRAGMENTOS DOCUMENTALES RECUPERADOS ===")
    if fragments:
        for i, f in enumerate(fragments, 1):
            lines.append(f"[{i}] Fuente: {f.fuente} | Relevancia: {f.score:.2f}")
            lines.append(f'"{f.content[:600]}"')
            lines.append("")
    else:
        lines.append(
            "No se han recuperado documentos para este activo en la base local."
        )
        lines.append("")

    lines.append("=== GRAFICOS DISPONIBLES ===")
    if chart_paths:
        from luzia_finance.analytics.charts import _CHART_LABELS

        for name, path in chart_paths.items():
            lines.append(f"- {_CHART_LABELS.get(name, name)}: {path}")
    else:
        lines.append("No hay graficos disponibles.")
    lines.append("")

    lines += [
        "=== LIMITACIONES CONOCIDAS ===",
        "- Los datos de mercado son historicos. No garantizan comportamiento futuro.",
        "- No se incluyen datos fundamentales ni indicadores macroeconomicos.",
        "- El analisis no contempla eventos extraordinarios ni riesgos geopoliticos.",
        f"- {'Metricas simuladas. ' if metrics.simulated else ''}La base documental es limitada.",
        "",
        "=== INSTRUCCIONES DE REDACCION ===",
        "Redacta una seccion de analisis narrativo con las siguientes subsecciones:",
        "1. Contexto del activo (2-3 frases)",
        "2. Interpretacion de metricas (basate solo en los valores proporcionados)",
        "3. Evidencias documentales (cita fragmentos con su fuente; si no hay, indicalo)",
        "4. Riesgos e incertidumbres identificados",
        "5. Disclaimer: una frase que aclare que este informe es academico y no constituye asesoramiento financiero.",
        "",
        "No recomiendes operaciones de ninguna clase.",
        "No uses conocimiento externo al contexto recibido.",
    ]

    return "\n".join(lines)
