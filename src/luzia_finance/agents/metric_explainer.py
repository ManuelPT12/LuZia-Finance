"""Explicaciones deterministas de metricas financieras.

No usa LLM ni pasa por el ReviewerAgent. Genera texto educativo anclado
en las metricas ya calculadas del contexto activo.
"""

from __future__ import annotations

_DISCLAIMER = (
    "Esta explicacion es informativa y educativa. "
    "No constituye asesoramiento financiero ni predice comportamiento futuro."
)

# Claves de metrica normalizadas -> (titulo, explicacion base)
_EXPLANATIONS: dict[str, tuple[str, str]] = {
    "volatility": (
        "Volatilidad anualizada",
        (
            "La **volatilidad anualizada** mide cuánto tiende a variar el precio "
            "de un activo a lo largo del tiempo, expresado como porcentaje anual. "
            "Se calcula a partir de la desviación estándar de los retornos diarios, "
            "escalada al año. "
            "Una volatilidad alta implica oscilaciones de precio más intensas, "
            "tanto al alza como a la baja. "
            "No indica la dirección del movimiento ni permite predecir el futuro."
        ),
    ),
    "return": (
        "Retorno acumulado",
        (
            "El **retorno acumulado** es el porcentaje de ganancia o pérdida "
            "total del activo durante el periodo analizado. "
            "Se calcula comparando el precio final con el precio inicial del periodo. "
            "Describe el resultado histórico observado; "
            "no predice rentabilidad futura."
        ),
    ),
    "drawdown": (
        "Drawdown máximo",
        (
            "El **drawdown máximo** es la mayor caída porcentual desde un máximo "
            "relativo hasta el mínimo posterior, dentro del periodo analizado. "
            "Refleja la peor racha histórica que habría sufrido un inversor "
            "que mantuviera la posición desde el pico. "
            "Un drawdown mayor indica una caída más pronunciada "
            "en algún momento del periodo."
        ),
    ),
    "var": (
        "VaR histórico 95 %",
        (
            "El **VaR histórico diario al 95 %** (Value at Risk) "
            "es el percentil del 5 % de los retornos diarios históricos del activo. "
            "Indica que, históricamente, en un día adverso típico la pérdida "
            "podría alcanzar ese porcentaje o más, "
            "con una frecuencia aproximada del 5 % de los días. "
            "No garantiza que esa sea la pérdida máxima posible "
            "ni que ocurra mañana."
        ),
    ),
    "correlation": (
        "Correlación",
        (
            "La **correlación** mide hasta qué punto los movimientos de precio "
            "de dos activos tienden a coincidir. "
            "Un valor cercano a +1 indica que suelen moverse en la misma dirección; "
            "cercano a -1, que suelen moverse en sentidos opuestos; "
            "cercano a 0, que sus movimientos no están relacionados históricamente. "
            "Una correlación alta no implica causalidad "
            "ni predice comportamiento futuro."
        ),
    ),
    "risk_summary": (
        "Métricas de riesgo",
        (
            "Las **métricas de riesgo** describen el comportamiento histórico "
            "de un activo frente a la incertidumbre: "
            "cuánto oscilaron sus precios (volatilidad), "
            "cuánto cayeron en el peor momento (drawdown) "
            "y cuál fue la pérdida diaria típica en días adversos (VaR). "
            "Son indicadores históricos; no permiten predecir el futuro."
        ),
    ),
    "annualized_return": (
        "Retorno anualizado",
        (
            "El **retorno anualizado** convierte el retorno total del periodo "
            "a una tasa equivalente por año, facilitando comparar activos "
            "con horizontes temporales distintos. "
            "Un retorno anualizado alto en un periodo pasado "
            "no garantiza que se repita."
        ),
    ),
}


def explain_metric(
    metric_key: str,
    *,
    comparison_values: list[tuple[str, str, float]] | None = None,
) -> str:
    """Genera una explicacion educativa de la metrica con contextualizacion.

    metric_key: clave normalizada ("volatility", "return", "drawdown", "var",
                "correlation", "risk_summary", "annualized_return").
    comparison_values: lista de (ticker, nombre, valor_pct) para contextualizar.
    """
    title, base = _EXPLANATIONS.get(metric_key, _EXPLANATIONS["risk_summary"])
    parts: list[str] = [f"**{title}**", "", base]

    if comparison_values:
        parts.append("")
        parts.append("En esta comparación:")
        for ticker, name, value in comparison_values:
            parts.append(f"- **{name} ({ticker})**: {value:.2f} %")
        parts.append(
            "Esto significa que las diferencias observadas reflejan "
            "el comportamiento histórico durante el periodo analizado."
        )

    parts += ["", _DISCLAIMER]
    return "\n".join(parts)


def metric_key_from_type(metric_type: str) -> str:
    """Normaliza el tipo de metrica interno al key del explicador."""
    _MAP = {
        "volatility": "volatility",
        "return": "return",
        "drawdown": "drawdown",
        "var": "var",
        "correlation": "correlation",
        "risk_summary": "risk_summary",
        "annualized_return": "annualized_return",
    }
    return _MAP.get(metric_type, "risk_summary")
