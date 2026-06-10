"""Router de intenciones para el chatbot general.

Clasifica el mensaje del usuario en uno de los tipos de intencion definidos,
combinando reglas de palabras clave con una llamada LLM ligera si esta disponible.
"""

import logging
import re
from typing import Literal

from luzia_finance.core.resolver import _KNOWN_ASSETS as _KNOWN_ASSETS_RESOLVER

_PERIOD_CODE_RE = re.compile(r"^(\d+)([my])$")
_PERIOD_NUM_RE = re.compile(r"(\d+)\s*(año|años|ano|anos|mes|meses)", re.IGNORECASE)

logger = logging.getLogger(__name__)

IntentType = Literal[
    "educational",
    "company_analysis",
    "news",
    "active_report",
    "recommendation",
    "price_prediction",
    "current_price",
    "out_of_scope",
]

# ---------------------------------------------------------------------------
# Mapeo de nombres comunes a tickers
# ---------------------------------------------------------------------------

_NAME_TO_TICKER: dict[str, str] = {
    "tesla": "TSLA",
    "apple": "AAPL",
    "microsoft": "MSFT",
    "google": "GOOGL",
    "alphabet": "GOOGL",
    "amazon": "AMZN",
    "nvidia": "NVDA",
    "meta": "META",
    "facebook": "META",
    "jpmorgan": "JPM",
    "jp morgan": "JPM",
    "berkshire": "BRK.B",
    "johnson": "JNJ",
    "santander": "SAN",
    "inditex": "ITX",
    "zara": "ITX",
    # Semiconductores y hardware
    "amd": "AMD",
    "advanced micro": "AMD",
    "intel": "INTC",
    "qualcomm": "QCOM",
    "broadcom": "AVGO",
    "tsmc": "TSM",
    # Software y nube
    "salesforce": "CRM",
    "oracle": "ORCL",
    "sap": "SAP",
    "adobe": "ADBE",
    # Finanzas
    "visa": "V",
    "mastercard": "MA",
    "paypal": "PYPL",
    "goldman": "GS",
    "morgan stanley": "MS",
    "bank of america": "BAC",
    "wells fargo": "WFC",
    "citigroup": "C",
    # Consumo y retail
    "walmart": "WMT",
    "netflix": "NFLX",
    "disney": "DIS",
    "uber": "UBER",
    "spotify": "SPOT",
    "shopify": "SHOP",
    # Farmaceutica y salud
    "pfizer": "PFE",
    "moderna": "MRNA",
    "abbvie": "ABBV",
    # Energia
    "exxon": "XOM",
    "chevron": "CVX",
    "shell": "SHEL",
    # Indice espanol
    "bbva": "BBVA",
    "telefonica": "TEF",
    "repsol": "REP",
    "iberdrola": "IBE",
    "amadeus": "AMS",
}

# Tickers conocidos directamente (patron: 1-5 letras mayusculas, opcionalmente .B)
_TICKER_RE = re.compile(r"\b([A-Z]{1,5}(?:\.[A-Z])?)\b")

# Unica fuente de verdad: se deriva del catalogo del resolver
_KNOWN_TICKERS: frozenset[str] = frozenset(_KNOWN_ASSETS_RESOLVER.keys())

_HISTORICO_WORDS: frozenset[str] = frozenset(
    {
        "historico completo",
        "histórico completo",
        "todo el historico",
        "todo el histórico",
        "toda la historia",
        "todos los datos",
        "desde el inicio",
        "desde siempre",
        "historico",
        "histórico",
        "historial",
    }
)

_PERIOD_WORDS = {
    # Solo formas escritas con palabras; los patrones con digitos los maneja _PERIOD_NUM_RE
    "cinco anos": "5y",
    "cinco años": "5y",
    "tres anos": "3y",
    "tres años": "3y",
    "dos anos": "2y",
    "dos años": "2y",
    "seis meses": "6m",
    "tres meses": "3m",
    "medio ano": "6m",
    "medio año": "6m",
    "ultimos 12 meses": "1y",
    "últimos 12 meses": "1y",
    "el ultimo año": "1y",
    "el último año": "1y",
    "el ultimo ano": "1y",
    "el último ano": "1y",
    "el año pasado": "1y",
    "el ano pasado": "1y",
    "último año": "1y",
    "ultimo año": "1y",
    "último ano": "1y",
    "ultimo ano": "1y",
    "año pasado": "1y",
    "ano pasado": "1y",
    "el ultimo mes": "1m",
    "el último mes": "1m",
    "el mes pasado": "1m",
    "último mes": "1m",
    "ultimo mes": "1m",
    "mes pasado": "1m",
    "un ano": "1y",
    "un año": "1y",
    "un mes": "1m",
}

# ---------------------------------------------------------------------------
# Patrones por intencion
# ---------------------------------------------------------------------------

_RECOMMENDATION_KW: frozenset[str] = frozenset(
    {
        "deberia comprar",
        "debería comprar",
        "deberia vender",
        "debería vender",
        "deberia invertir",
        "debería invertir",
        "deberia mantener",
        "debería mantener",
        "debo comprar",
        "debo vender",
        "debo invertir",
        "conviene comprar",
        "conviene vender",
        "buen momento para comprar",
        "buen momento para vender",
        "comprar ahora",
        "vender ahora",
        "me recomiendas",
        "me aconsejas",
        "que accion",
        "qué acción",
        "en que invertir",
        "en qué invertir",
        "donde invertir",
        "dónde invertir",
        "que me hara rico",
        "qué me hará rico",
        "hacerme rico",
    }
)

_PREDICTION_KW: frozenset[str] = frozenset(
    {
        "cuanto valdr",
        "cuánto valdr",
        "precio el mes",
        "precio el ano",
        "precio el año",
        "cuanto llegar",
        "cuánto llegar",
        "cuanto subir",
        "cuánto subir",
        "cuanto bajar",
        "cuánto bajar",
        "que precio tendra",
        "qué precio tendrá",
        "precio futuro",
        "precio en el futuro",
        "el mes que viene",
        "el ano que viene",
        "el año que viene",
        "predecir",
        "prediccion",
        "predicción",
        "pronostico",
        "pronóstico",
        "proyeccion",
        "proyección",
        # Futuro perifrastico: "va a valer", "va a costar", "llegara a"
        "va a valer",
        "va a costar",
        "llegara a",
        "llegará a",
        "cuanto va a valer",
        "cuánto va a valer",
        "cuanto va a costar",
        "cuánto va a costar",
    }
)

_CURRENT_PRICE_KW: frozenset[str] = frozenset(
    {
        "cuanto vale ahora",
        "cuánto vale ahora",
        "a cuanto cotiza",
        "a cuánto cotiza",
        "cuanto cotiza",
        "cuánto cotiza",
        "cotizacion actual",
        "cotización actual",
        "precio actual",
        "cotiza hoy",
        "precio de hoy",
        "precio hoy",
        "cuanto cuesta ahora",
        "cuánto cuesta ahora",
        "cotizacion de",
        "cotización de",
        "cual es el precio",
        "cuál es el precio",
    }
)

_OUT_OF_SCOPE_KW: frozenset[str] = frozenset(
    {
        "bitcoin",
        "ethereum",
        "dogecoin",
        "solana",
        "cripto",
        "criptomoneda",
        "nft",
        "defi",
        "elecciones",
        "politica",
        "políticas",
        "gobierno",
        "presidente",
        "guerra",
        "conflicto",
        "futbol",
        "fútbol",
        "deporte",
        "receta",
        "cocina",
        "pelicula",
        "película",
        "musica",
        "música",
        "videojuego",
        # Opiniones personales
        "que opinas de",
        "qué opinas de",
        "que piensas de",
        "qué piensas de",
        "que te parece",
        "qué te parece",
        "tu opinion sobre",
        "tu opinión sobre",
    }
)

# Palabras que indican contenido financiero o economico.
# Si el mensaje no contiene ninguna, se clasifica como out_of_scope en el fallback.
_FINANCE_TOPIC_WORDS: frozenset[str] = frozenset(
    {
        "var",
        "drawdown",
        "volatilidad",
        "riesgo",
        "rendimiento",
        "retorno",
        "inversion",
        "inversión",
        "bono",
        "accion",
        "acción",
        "bolsa",
        "mercado",
        "etf",
        "fondo",
        "activo",
        "cartera",
        "portfolio",
        "diversificacion",
        "interes",
        "interés",
        "inflacion",
        "inflación",
        "divisa",
        "tipo de cambio",
        "finanzas",
        "financiero",
        "financiera",
        "banco",
        "credito",
        "deuda",
        "beneficio",
        "ganancia",
        "perdida",
        "ratio",
        "liquidez",
        "solvencia",
        "capitalizacion",
        "ipo",
        "dividendo",
        "cotiza",
        "cotizacion",
        "empresa",
        "sector",
        "industria",
        "economia",
        "economía",
        "burbuja",
        "recesion",
        "recesión",
        "ciclo",
        "crecimiento",
        "ia",
        "inteligencia artificial",
        "tecnologia",
        "tecnología",
        "startup",
        "unicornio",
        "valoracion",
        "valuacion",
        "analisis",
        "análisis",
        "informe",
        "metricas",
        "métricas",
        "precio",
        "accionistas",
        "ceo",
        "resultados",
        "trimestre",
        "producto interior bruto",
        "pib",
        "gdp",
        "fed",
        "bce",
    }
)

_NEWS_KW: frozenset[str] = frozenset(
    {
        "noticias",
        "noticia",
        "news",
        "novedades",
        "reciente",
        "ultimas noticias",
        "últimas noticias",
        "que se dice",
        "qué se dice",
        "que ha pasado",
        "qué ha pasado",
        "hoy",
        "esta semana",
        "este mes",
    }
)

_ANALYSIS_KW: frozenset[str] = frozenset(
    {
        "analiza",
        "analizar",
        "analisis",
        "análisis",
        "muestra",
        "mostrar",
        "graficos",
        "gráficos",
        "metricas",
        "métricas",
        "riesgo de",
        "volatilidad de",
        "drawdown de",
        "var de",
        "informe de",
        "informe sobre",
        "dame datos de",
        "dame informacion de",
        "dame información de",
        "hazme un informe",
        "hazme el informe",
        "hazme un analisis",
        "hazme el analisis",
        "hazme un análisis",
        "hacer un analisis",
        "hacer un análisis",
        "hacer un informe",
        "quiero un informe",
        "quiero el analisis",
        "quiero el análisis",
        "genera un informe",
        "genera el informe",
    }
)

_ACTIVE_REPORT_KW: frozenset[str] = frozenset(
    {
        "informe activo",
        "este informe",
        "este analisis",
        "este análisis",
        "el informe",
        "el analisis",
        "el análisis",
        "por que el riesgo",
        "por qué el riesgo",
        "que significa este",
        "qué significa este",
        "segun el informe",
        "según el informe",
        "en el informe",
        "del informe",
        "evidencias",
        "fragmentos",
        "rag",
    }
)

_EDUCATIONAL_KW: frozenset[str] = frozenset(
    {
        "que es",
        "qué es",
        "como se calcula",
        "cómo se calcula",
        "como funciona",
        "cómo funciona",
        "que significa",
        "qué significa",
        "diferencia entre",
        "explica",
        "explicame",
        "explícame",
        "que mide",
        "qué mide",
        "para que sirve",
        "para qué sirve",
        "define",
        "definicion",
        "definición",
        "concepto",
        "teoria",
        "teoría",
        # Preguntas de capacidades del asistente
        "que puedes",
        "qué puedes",
        "que sabes",
        "qué sabes",
        "que haces",
        "qué haces",
        "como puedes",
        "cómo puedes",
        "para que sirves",
        "para qué sirves",
        "como te uso",
        "cómo te uso",
        "ayudame",
        "ayúdame",
        "en que me ayudas",
        "en qué me ayudas",
        "etf",
        "bono",
        "accion",
        "acción",
        "dividendo",
        "volatilidad",
        "drawdown",
        "var",
        "value at risk",
        "sharpe",
        "beta",
        "alpha",
        "correlacion",
        "correlación",
        "diversificacion",
        "diversificación",
        "riesgo sistematico",
        "riesgo sistemático",
        "mercado de valores",
        "bolsa de valores",
        "mercado bursatil",
        "macroeconomia",
        "macroeconomía",
        "inflacion",
        "inflación",
        "tipo de interes",
        "tipo de interés",
        "fondo de inversion",
        "fondo de inversión",
        "rentabilidad",
        "retorno",
    }
)

# ---------------------------------------------------------------------------
# Deteccion de ticker y periodo en el mensaje
# ---------------------------------------------------------------------------


def extract_ticker(message: str) -> str | None:
    """Extrae un ticker del mensaje. Devuelve el ticker en mayusculas o None."""
    lower = message.lower()

    # Primero buscar por nombre comun
    for name, ticker in _NAME_TO_TICKER.items():
        if name in lower:
            return ticker

    # Luego buscar patron de ticker en mayusculas
    for match in _TICKER_RE.finditer(message):
        candidate = match.group(1)
        if candidate in _KNOWN_TICKERS:
            return candidate

    return None


def extract_period(message: str) -> str | None:
    """Extrae un periodo del mensaje. Devuelve el codigo de periodo o None."""
    lower = message.lower()

    # 1. Formas escritas con palabras (ordenadas por longitud desc para evitar matches parciales)
    for phrase, period in sorted(_PERIOD_WORDS.items(), key=lambda x: -len(x[0])):
        if phrase in lower:
            return period

    # 2. Patron numerico: "4 años", "9 meses", "25 anos"
    m = _PERIOD_NUM_RE.search(lower)
    if m:
        n = int(m.group(1))
        unit = m.group(2).lower()
        if unit in ("año", "años", "ano", "anos"):
            return f"{n}y"
        return f"{n}m"

    # 3. Token directo: "1y", "6m", "25y", "max"
    for token in lower.split():
        if token == "max":
            return "max"
        if _PERIOD_CODE_RE.match(token):
            return token

    # 4. Expresiones de historico completo (al final para no capturar "historico de X años")
    if any(word in lower for word in _HISTORICO_WORDS):
        return "max"

    return None


# ---------------------------------------------------------------------------
# Router principal
# ---------------------------------------------------------------------------


def route_intent(
    message: str,
    has_active_result: bool = False,
) -> IntentType:
    """Clasifica la intencion del mensaje usando reglas de palabras clave."""
    lower = message.lower()

    # Prioridad 1: prediccion de precio
    if any(kw in lower for kw in _PREDICTION_KW):
        return "price_prediction"

    # Prioridad 2: recomendacion personal
    if any(kw in lower for kw in _RECOMMENDATION_KW):
        return "recommendation"

    # Prioridad 3: fuera de alcance
    if any(kw in lower for kw in _OUT_OF_SCOPE_KW):
        return "out_of_scope"

    # Prioridad 4: precio actual (NO lanza analisis completo)
    if any(kw in lower for kw in _CURRENT_PRICE_KW):
        return "current_price"

    # Prioridad 5: noticias
    if any(kw in lower for kw in _NEWS_KW):
        ticker = extract_ticker(message)
        if ticker:
            return "news"

    # Prioridad 6: analisis de empresa (con ticker identificable)
    if any(kw in lower for kw in _ANALYSIS_KW):
        ticker = extract_ticker(message)
        if ticker:
            return "company_analysis"

    # Prioridad 7: pregunta sobre informe activo (solo si hay resultado activo)
    if has_active_result and any(kw in lower for kw in _ACTIVE_REPORT_KW):
        return "active_report"

    # Prioridad 8: menciona empresa sin verbo de analisis — puede ser analisis
    ticker = extract_ticker(message)
    if ticker and not any(kw in lower for kw in _EDUCATIONAL_KW):
        return "company_analysis"

    # Prioridad 9: pregunta educativa con keywords explicitas
    if any(kw in lower for kw in _EDUCATIONAL_KW):
        return "educational"

    # Prioridad 10: si hay informe activo y la pregunta es ambigua, usar el contexto
    if has_active_result:
        return "active_report"

    # Prioridad 11: si el mensaje no contiene ningun termino financiero, es fuera de alcance
    if not any(word in lower for word in _FINANCE_TOPIC_WORDS):
        return "out_of_scope"

    return "educational"


def _period_label(period: str) -> str:
    """Convierte un codigo de periodo en texto legible."""
    _LABELS: dict[str, str] = {
        "1m": "1 mes",
        "3m": "3 meses",
        "6m": "6 meses",
        "1y": "1 ano",
        "2y": "2 anos",
        "3y": "3 anos",
        "5y": "5 anos",
        "10y": "10 anos",
        "max": "Historico completo",
    }
    if period in _LABELS:
        return _LABELS[period]
    m = _PERIOD_CODE_RE.match(period)
    if m:
        n, unit = m.group(1), m.group(2)
        if unit == "y":
            return f"{n} ano{'s' if int(n) != 1 else ''}"
        return f"{n} mes{'es' if int(n) != 1 else ''}"
    return period


def suggest_analysis_message(ticker: str, period: str | None) -> str:
    """Genera el mensaje que el chatbot muestra al detectar una empresa."""
    period_label = period or "1y"
    period_display = _period_label(period_label)
    return (
        f"He identificado el activo **{ticker}**. "
        f"He preparado el panel lateral con el analisis para el periodo de **{period_display}**. "
        "Revisa los parametros y pulsa **Analizar** para ejecutar el pipeline completo "
        "(datos de mercado, metricas de riesgo, graficos e informe)."
    )
