"""
Funciones puras de riesgo. Sin efectos laterales, sin I/O, sin dependencias externas.
Entrada: listas de floats. Salida: float.
"""

import math


def compute_returns(closes: list[float]) -> list[float]:
    """Retornos simples diarios: (P_t - P_{t-1}) / P_{t-1}.

    Filtra valores no finitos (nan, inf) que pueden aparecer en datos reales.
    """
    if len(closes) < 2:
        return []
    returns = [
        (closes[i] - closes[i - 1]) / closes[i - 1]
        for i in range(1, len(closes))
        if closes[i - 1] != 0.0
    ]
    return [r for r in returns if math.isfinite(r)]


def annualized_volatility(returns: list[float], trading_days: int = 252) -> float:
    """Desviacion estandar muestral de retornos diarios, anualizada."""
    n = len(returns)
    if n < 2:
        raise ValueError(
            f"Se necesitan al menos 2 retornos para calcular volatilidad; "
            f"se recibieron {n}."
        )
    mean = sum(returns) / n
    variance = sum((r - mean) ** 2 for r in returns) / (n - 1)
    return math.sqrt(variance) * math.sqrt(trading_days)


def historical_var(returns: list[float], confidence: float = 0.95) -> float:
    """VaR historico: percentil (1 - confidence) de los retornos diarios.

    Devuelve un valor negativo (perdida esperada al nivel de confianza dado).
    Usa interpolacion lineal entre los dos valores mas cercanos al percentil.
    """
    if not returns:
        raise ValueError("La lista de retornos esta vacia.")
    if not 0 < confidence < 1:
        raise ValueError(f"confidence debe estar en (0, 1); se recibio {confidence}.")

    sorted_r = sorted(returns)
    n = len(sorted_r)
    target = (1 - confidence) * (n - 1)
    low = int(target)
    high = low + 1
    if high >= n:
        return sorted_r[low]
    fraction = target - low
    return sorted_r[low] + fraction * (sorted_r[high] - sorted_r[low])


def max_drawdown(closes: list[float]) -> float:
    """Caida maxima desde maximo historico (pico a valle). Devuelve un valor <= 0."""
    if len(closes) < 2:
        return 0.0
    peak = closes[0]
    worst = 0.0
    for price in closes:
        if price > peak:
            peak = price
        if peak > 0:
            dd = (price - peak) / peak
            if dd < worst:
                worst = dd
    return worst


def mean_return_annualized(returns: list[float], trading_days: int = 252) -> float:
    """Media aritmetica de los retornos diarios, anualizada."""
    if not returns:
        raise ValueError("La lista de retornos esta vacia.")
    return (sum(returns) / len(returns)) * trading_days


def rolling_volatility(
    closes: list[float],
    window: int = 30,
    trading_days: int = 252,
) -> list[float]:
    """Volatilidad movil anualizada usando desviacion estandar muestral.

    Devuelve una lista de longitud max(0, len(returns) - window).
    Cada elemento es la std muestral de la ventana × sqrt(trading_days).
    Devuelve lista vacia si no hay suficientes datos.
    """
    if len(closes) < window + 2:
        return []
    returns = compute_returns(closes)
    result: list[float] = []
    for i in range(window, len(returns)):
        window_slice = returns[i - window : i]
        n = len(window_slice)
        if n < 2:
            continue
        mean = sum(window_slice) / n
        variance = sum((r - mean) ** 2 for r in window_slice) / (n - 1)
        result.append(math.sqrt(variance) * math.sqrt(trading_days))
    return result
