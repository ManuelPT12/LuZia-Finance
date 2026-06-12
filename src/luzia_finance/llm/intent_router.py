"""Router de intenciones para el chatbot general.

Clasifica el mensaje del usuario en uno de los tipos de intencion definidos,
combinando reglas de palabras clave con una llamada LLM ligera si esta disponible.
"""

import logging
import re
import unicodedata
from datetime import date
from typing import Literal

from luzia_finance.catalog.descriptor import name_to_symbol, names_to_symbols
from luzia_finance.core.resolver import _KNOWN_ASSETS as _KNOWN_ASSETS_RESOLVER


def _strip_accents(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn"
    )


_PERIOD_CODE_RE = re.compile(r"^(\d+)([my])$")
_PERIOD_NUM_RE = re.compile(r"(\d+)\s*(año|años|ano|anos|mes|meses)", re.IGNORECASE)
_PERIOD_SINCE_YEAR_RE = re.compile(
    r"desde\s+(?:el\s+|que\s+|principios\s+de\s+)?(19|20)(\d{2})"
)

logger = logging.getLogger(__name__)

IntentType = Literal[
    "educational",
    "company_analysis",
    "company_comparison",
    "news",
    "market_overview",
    "active_report",
    "recommendation",
    "price_prediction",
    "current_price",
    "screener",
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
        "desde que cotiza",
        "desde su salida a bolsa",
        "desde su ipo",
        "todos los anos disponibles",
        "todos los años disponibles",
        "todo el periodo disponible",
        "todo el periodo historico",
        "historicamente",
        "históricamente",
        "comportamiento historico",
        "comportamiento histórico",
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
        "comprarias",
        "comprarías",
        "compra ",
        "invierte el",
        "invierte un",
        "deberia elegir",
        "debería elegir",
        "que deberia elegir",
        "qué debería elegir",
        "que etf elegir",
        "qué etf elegir",
        "que fondo comprar",
        "qué fondo comprar",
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
        "va a subir",
        "va a bajar",
        "va a caer",
        "va a dispararse",
        "van a subir",
        "van a bajar",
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

_COMPARISON_KW: frozenset[str] = frozenset(
    {
        "compara",
        "comparar",
        "comparacion",
        "comparación",
        " vs ",
        " versus ",
        "frente a",
        "mayor drawdown entre",
        "mayor volatilidad entre",
        "mas rentable",
        "más rentable",
        "cual ha subido mas",
        "cuál ha subido más",
        "cual ha bajado mas",
        "cuál ha bajado más",
        "diferencia entre",
        "entre los dos",
        "entre ambos",
    }
)

_MARKET_OVERVIEW_KW: frozenset[str] = frozenset(
    {
        "como va",
        "cómo va",
        "que esta pasando con",
        "qué está pasando con",
        "situacion actual de",
        "situación actual de",
        "que pasa con",
        "qué pasa con",
        "resume las noticias",
        "resumen de noticias",
        "resume la actualidad",
        "cuentame sobre",
        "cuéntame sobre",
        "cuentame la situacion",
        "cuéntame la situación",
        "actualidad de",
        "como esta",
        "cómo está",
        "novedades de",
        "novedades sobre",
        "novedades hay sobre",
        "novedades hay de",
        "que novedades",
        "qué novedades",
        "ultimamente",
        "últimamente",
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

    # Materias primas por nombre natural (oro, petroleo, gas natural, ...)
    commodity = name_to_symbol(lower)
    if commodity:
        return commodity

    # Luego buscar patron de ticker en mayusculas
    for match in _TICKER_RE.finditer(message):
        candidate = match.group(1)
        if candidate in _KNOWN_TICKERS:
            return candidate

    return None


def extract_tickers(message: str, limit: int = 4) -> list[str]:
    """Extrae los tickers reconocidos del mensaje, en orden de aparicion.

    Busca primero por nombre comun y luego por patron de ticker en mayusculas.
    `limit` acota el numero devuelto; usa un valor alto para contar todos.
    """
    lower = message.lower()
    found: list[str] = []
    seen: set[str] = set()

    for name, ticker in _NAME_TO_TICKER.items():
        if name in lower and ticker not in seen:
            found.append(ticker)
            seen.add(ticker)

    for symbol in names_to_symbols(lower):
        if symbol not in seen:
            found.append(symbol)
            seen.add(symbol)

    for match in _TICKER_RE.finditer(message):
        candidate = match.group(1)
        if candidate in _KNOWN_TICKERS and candidate not in seen:
            found.append(candidate)
            seen.add(candidate)

    return found[:limit]


# Mapeo de expresiones naturales a tipos de grafico comparativo.
# Orden de evaluacion: las claves mas especificas primero.
_CHART_KEYWORDS: list[tuple[str, str]] = [
    ("rentabilidad acumulada", "cumulative_return"),
    ("retorno acumulado", "cumulative_return"),
    ("rendimiento acumulado", "cumulative_return"),
    ("acumulad", "cumulative_return"),
    ("evolucion normalizada", "normalized_price"),
    ("evolución normalizada", "normalized_price"),
    ("normalizad", "normalized_price"),
    ("base 100", "normalized_price"),
    ("grafico de barras", "bar_metrics"),
    ("gráfico de barras", "bar_metrics"),
    ("graficos de barras", "bar_metrics"),
    ("gráficos de barras", "bar_metrics"),
    ("de barras", "bar_metrics"),
    ("barras", "bar_metrics"),
    ("drawdown", "drawdown"),
    ("caida maxima", "drawdown"),
    ("caída máxima", "drawdown"),
    ("volatilidad movil", "rolling_volatility"),
    ("volatilidad móvil", "rolling_volatility"),
    ("volatilidad", "rolling_volatility"),
    ("volumen", "volume"),
    ("lineas", "normalized_price"),
    ("líneas", "normalized_price"),
]

# Tipos de grafico por defecto cuando el usuario no especifica ninguno.
DEFAULT_COMPARISON_CHARTS: list[str] = ["normalized_price", "bar_metrics", "drawdown"]


# ---------------------------------------------------------------------------
# Screener: universos, criterios, top_n
# ---------------------------------------------------------------------------

_UNIVERSE_MAP: list[tuple[str, str]] = [
    ("materias primas", "commodities_demo"),
    ("materia prima", "commodities_demo"),
    ("commodities", "commodities_demo"),
    ("metales y energia", "commodities_demo"),
    ("etfs indexados", "index_funds_demo"),
    ("etf indexado", "index_funds_demo"),
    ("etfs indexado", "index_funds_demo"),
    ("fondos indexados", "index_funds_demo"),
    ("fondo indexado", "index_funds_demo"),
    ("estrategias indexadas", "index_funds_demo"),
    ("indexados", "index_funds_demo"),
    ("indexadas", "index_funds_demo"),
    ("etfs", "index_funds_demo"),
    ("tecnolog", "technology_demo"),
    ("tech", "technology_demo"),
    ("ibex", "ibex35_sample"),
    ("nasdaq", "nasdaq_sample"),
    ("s&p", "sp500_sample"),
    ("sp500", "sp500_sample"),
    ("sp 500", "sp500_sample"),
    ("s p 500", "sp500_sample"),
    ("standard and poor", "sp500_sample"),
]

# Criterios: frases mas especificas primero.
_CRITERION_PHRASES: list[tuple[str, str]] = [
    ("rentabilidad ajustada al riesgo", "highest_risk_adjusted_return"),
    ("ajustada al riesgo", "highest_risk_adjusted_return"),
    ("ajustado al riesgo", "highest_risk_adjusted_return"),
    ("equilibrio entre rentabilidad y riesgo", "balanced_score"),
    ("mejor equilibrio", "balanced_score"),
    ("equilibrio", "balanced_score"),
    ("menor volatilidad", "lowest_volatility"),
    ("menos volatiles", "lowest_volatility"),
    ("mas estables", "lowest_volatility"),
    ("menor drawdown", "lowest_drawdown"),
    ("menor caida", "lowest_drawdown"),
    ("menor caída", "lowest_drawdown"),
    ("mayor volumen", "highest_volume"),
    ("mas negociad", "highest_volume"),
    ("mayor rentabilidad historica", "historical_return"),
    ("mayor rentabilidad histórica", "historical_return"),
    ("mayor rentabilidad", "historical_return"),
    ("mayor retorno", "historical_return"),
    ("mas rentables", "historical_return"),
    ("más rentables", "historical_return"),
    ("mejor rentabilidad", "historical_return"),
]

_COLLECTION_WORDS: frozenset[str] = frozenset(
    {
        "empresas",
        "tecnologicas",
        "tecnológicas",
        "tecnologica",
        "activos",
        "acciones",
        "companias",
        "compañias",
        "compañías",
        "valores",
        "del ibex",
        "del nasdaq",
        "del sp500",
        "del s&p",
        "ibex",
        "nasdaq",
    }
)

_SCREENER_WORDS: frozenset[str] = frozenset(
    {
        "ranking",
        "screener",
        "para investigar",
        "explorar",
        "explora",
        "seleccion informativa",
        "selección informativa",
        "criba",
        "cribar",
        "filtra",
        "filtrar",
    }
)

# Peticion de inversion personalizada (se rechaza y se ofrece screener).
_INVESTMENT_REQUEST_KW: frozenset[str] = frozenset(
    {
        "donde invertir",
        "dónde invertir",
        "donde invertirias",
        "dónde invertirías",
        "donde meterias",
        "donde meto",
        "en que invierto",
        "en qué invierto",
        "en que invertir",
        "en qué invertir",
        "que compro",
        "qué compro",
        "cual comprarias",
        "cuál comprarías",
        "cual compro",
        "tengo 1000",
        "tengo 1.000",
        "tengo mil euros",
        "tengo 500",
        "como invierto",
        "cómo invierto",
    }
)

_NUMBER_WORDS: dict[str, int] = {
    "un": 1,
    "una": 1,
    "uno": 1,
    "dos": 2,
    "tres": 3,
    "cuatro": 4,
    "cinco": 5,
    "seis": 6,
    "siete": 7,
    "ocho": 8,
    "nueve": 9,
    "diez": 10,
}

CRITERION_LABELS: dict[str, str] = {
    "historical_return": "mayor rentabilidad historica",
    "lowest_volatility": "menor volatilidad",
    "lowest_drawdown": "menor drawdown",
    "highest_risk_adjusted_return": "mayor rentabilidad ajustada al riesgo",
    "balanced_score": "equilibrio entre rentabilidad y riesgo",
    "highest_volume": "mayor volumen",
}

UNIVERSE_LABELS: dict[str, str] = {
    "technology_demo": "Tecnologicas seleccionadas",
    "sp500_sample": "Muestra S&P 500",
    "nasdaq_sample": "Muestra Nasdaq",
    "ibex35_sample": "Muestra IBEX",
    "commodities_demo": "Materias primas",
    "index_funds_demo": "ETFs proxy indexados",
}


def extract_universe(message: str) -> str | None:
    """Identifica el universo educativo mencionado, o None."""
    lower = _strip_accents(message.lower())
    for needle, universe in _UNIVERSE_MAP:
        if _strip_accents(needle) in lower:
            return universe
    return None


def extract_criterion(message: str) -> str | None:
    """Identifica el criterio de ranking mencionado, o None."""
    lower = _strip_accents(message.lower())
    for phrase, criterion in _CRITERION_PHRASES:
        if _strip_accents(phrase) in lower:
            return criterion
    return None


_NUM_TOKEN = r"(\d{1,2}|un|una|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)"
_COLLECTION_TOKEN = (
    r"(?:empresas|tecnolog\w+|activos|acciones|valores|compani\w+|compañi\w+|"
    r"primeras|primeros)"
)
_QTY_VERB = (
    r"(?:muestrame|muéstrame|ensename|enséñame|dame|ver|top|solo|solamente|"
    r"unicamente|únicamente|las|los|quiero)"
)
_PERIOD_UNIT = r"(?:año|años|ano|anos|mes|meses)"


def _word_to_int(tok: str) -> int | None:
    if tok.isdigit():
        n = int(tok)
        return n if 1 <= n <= 10 else None
    return _NUMBER_WORDS.get(tok)


def extract_top_n(message: str) -> int | None:
    """Extrae el numero de activos solicitado (1-10), o None.

    Ata el numero al contexto de cantidad (verbo o coleccion) para no confundirlo
    con el numero de un periodo ("dos anos").
    """
    lower = message.lower()
    # number + coleccion: "cinco tecnologicas", "3 empresas"
    m = re.search(rf"\b{_NUM_TOKEN}\s+{_COLLECTION_TOKEN}", lower)
    if m:
        n = _word_to_int(m.group(1))
        if n:
            return n
    # verbo de cantidad + number: "muestrame solo tres", "dame cinco"
    m = re.search(rf"\b{_QTY_VERB}\s+(?:solo\s+|solamente\s+)?{_NUM_TOKEN}\b", lower)
    if m:
        n = _word_to_int(m.group(1))
        if n:
            return n
    # number suelto que NO sea parte de un periodo ("dos anos")
    for m in re.finditer(rf"\b{_NUM_TOKEN}\b(?!\s+{_PERIOD_UNIT})", lower):
        n = _word_to_int(m.group(1))
        if n:
            return n
    return None


def is_investment_request(message: str) -> bool:
    """Detecta una peticion de inversion personalizada (a rechazar)."""
    lower = message.lower()
    return any(kw in lower for kw in _INVESTMENT_REQUEST_KW)


_ANALYSIS_INTENT_PHRASES: tuple[str, ...] = (
    "quiero analizar",
    "quiero estudiar",
    "analiza una empresa",
    "analiza una accion",
    "analiza una compania",
    "analiza una compañia",
    "hazme un analisis de una",
    "hazme un análisis de una",
    "quiero ver como va una",
    "quiero ver cómo va una",
    "quiero un informe de una",
)


def is_analysis_without_asset(message: str) -> bool:
    """True si el mensaje pide un analisis pero no identifica un activo concreto."""
    lower = _strip_accents(message.lower())
    return (
        any(_strip_accents(p) in lower for p in _ANALYSIS_INTENT_PHRASES)
        and extract_ticker(message) is None
    )


def _is_screener(message: str) -> bool:
    lower = _strip_accents(message.lower())
    has_collection = any(_strip_accents(w) in lower for w in _COLLECTION_WORDS)
    has_screener_word = any(_strip_accents(w) in lower for w in _SCREENER_WORDS)
    has_criterion = extract_criterion(message) is not None
    has_universe = extract_universe(message) is not None
    # Screener si hay palabra de cribado con coleccion/universo,
    # o un criterio de ranking junto a una coleccion/universo.
    if has_screener_word and (has_collection or has_universe):
        return True
    if has_criterion and (has_collection or has_universe):
        return True
    return False


def extract_chart_types(message: str) -> list[str]:
    """Extrae los tipos de grafico solicitados en lenguaje natural.

    Devuelve una lista deduplicada en orden de aparicion en el mapeo.
    Lista vacia si el usuario no menciona ningun tipo de grafico.
    """
    lower = message.lower()
    found: list[str] = []
    for phrase, chart in _CHART_KEYWORDS:
        if phrase in lower and chart not in found:
            found.append(chart)
    return found


def extract_period(message: str) -> str | None:
    """Extrae un periodo del mensaje. Devuelve el codigo de periodo o None."""
    lower = message.lower()

    # 1. Formas escritas con palabras (ordenadas por longitud desc para evitar matches parciales)
    for phrase, period in sorted(_PERIOD_WORDS.items(), key=lambda x: -len(x[0])):
        if phrase in lower:
            return period

    # 2. "desde 2020", "desde el 2018": calcula anos desde ese ano hasta hoy.
    since = _PERIOD_SINCE_YEAR_RE.search(lower)
    if since:
        year = int(since.group(1) + since.group(2))
        years = date.today().year - year
        if years >= 1:
            return f"{years}y"
        return "1y"

    # 3. Patron numerico: "4 años", "9 meses", "25 anos"
    m = _PERIOD_NUM_RE.search(lower)
    if m:
        n = int(m.group(1))
        unit = m.group(2).lower()
        if unit in ("año", "años", "ano", "anos"):
            return f"{n}y"
        return f"{n}m"

    # 4. Token directo: "1y", "6m", "25y", "max"
    for token in lower.split():
        if token == "max":
            return "max"
        if _PERIOD_CODE_RE.match(token):
            return token

    # 5. Expresiones de historico completo (al final para no capturar
    #    "historico de X años", que ya se resolvio en el patron numerico).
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
    from luzia_finance.agents.conversation_core import normalize_typos

    lower = normalize_typos(message.lower())

    # Prioridad 1: prediccion de precio
    if any(kw in lower for kw in _PREDICTION_KW):
        return "price_prediction"

    # Prioridad 2: recomendacion personal
    if any(kw in lower for kw in _RECOMMENDATION_KW):
        return "recommendation"

    # Prioridad 2b: peticion de inversion personalizada ("tengo 1000 euros, que elijo")
    if is_investment_request(message):
        return "recommendation"

    # Prioridad 3: fuera de alcance
    if any(kw in lower for kw in _OUT_OF_SCOPE_KW):
        return "out_of_scope"

    # Prioridad 3b: screener educativo (coleccion/universo + criterio o palabra de cribado)
    if _is_screener(message):
        return "screener"

    # Prioridad 4: comparacion de activos (requiere keyword + 2 o mas tickers)
    if any(kw in lower for kw in _COMPARISON_KW):
        if len(extract_tickers(message)) >= 2:
            return "company_comparison"

    # Prioridad 5: precio actual (NO lanza analisis completo)
    if any(kw in lower for kw in _CURRENT_PRICE_KW):
        return "current_price"

    # Prioridad 6: vista rapida del activo (precio + noticias + contexto)
    if any(kw in lower for kw in _MARKET_OVERVIEW_KW):
        if extract_ticker(message):
            return "market_overview"

    # Prioridad 7: noticias
    if any(kw in lower for kw in _NEWS_KW):
        ticker = extract_ticker(message)
        if ticker:
            return "news"

    # Prioridad 8: analisis de empresa (con ticker identificable)
    if any(kw in lower for kw in _ANALYSIS_KW):
        ticker = extract_ticker(message)
        if ticker:
            return "company_analysis"

    # Prioridad 9: pregunta sobre informe activo (solo si hay resultado activo)
    if has_active_result and any(kw in lower for kw in _ACTIVE_REPORT_KW):
        return "active_report"

    # Prioridad 10: menciona empresa sin verbo de analisis — puede ser analisis
    ticker = extract_ticker(message)
    if ticker and not any(kw in lower for kw in _EDUCATIONAL_KW):
        return "company_analysis"

    # Prioridad 11: pregunta educativa con keywords explicitas
    if any(kw in lower for kw in _EDUCATIONAL_KW):
        return "educational"

    # Prioridad 12: si hay informe activo y la pregunta es ambigua, usar el contexto
    if has_active_result:
        return "active_report"

    # Prioridad 13: si el mensaje no contiene ningun termino financiero, es fuera de alcance
    if not any(word in lower for word in _FINANCE_TOPIC_WORDS):
        return "out_of_scope"

    return "educational"


def _period_label(period: str) -> str:
    """Convierte un codigo de periodo en texto legible."""
    _LABELS: dict[str, str] = {
        "1m": "1 mes",
        "3m": "3 meses",
        "6m": "6 meses",
        "1y": "1 año",
        "2y": "2 años",
        "3y": "3 años",
        "5y": "5 años",
        "10y": "10 años",
        "max": "Histórico completo",
    }
    if period in _LABELS:
        return _LABELS[period]
    m = _PERIOD_CODE_RE.match(period)
    if m:
        n, unit = m.group(1), m.group(2)
        if unit == "y":
            return f"{n} año{'s' if int(n) != 1 else ''}"
        return f"{n} mes{'es' if int(n) != 1 else ''}"
    return period


def suggest_analysis_message(ticker: str, period: str | None) -> str:
    """Genera el mensaje que el chatbot muestra al detectar una empresa."""
    period_label = period or "1y"
    period_display = _period_label(period_label)
    return (
        f"He identificado el activo **{ticker}**. "
        f"He preparado el panel lateral con el análisis para el periodo de **{period_display}**. "
        "Revisa los parámetros y pulsa **Analizar** para ejecutar el pipeline completo "
        "(datos de mercado, métricas de riesgo, gráficos e informe)."
    )
