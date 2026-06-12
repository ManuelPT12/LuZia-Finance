"""Capa conversacional determinista: scope de respuesta y resolucion de referencias.

No llama al LLM ni inventa datos. Resuelve referencias del lenguaje natural ("lo",
"ambas", "la primera", "anadelo", "quitala") usando el contexto activo y decide la
profundidad minima de respuesta (ResponseScope). Es codigo puro y testeable.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field

from luzia_finance.agents.schemas import ResponseScope
from luzia_finance.llm.intent_router import (
    extract_chart_types,
    extract_period,
    extract_tickers,
)


def strip_accents(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn"
    )


# Errores ortograficos frecuentes -> forma correcta (en minusculas).
# Aplicar siempre sobre texto ya convertido a minusculas.
_TYPO_MAP: tuple[tuple[str, str], ...] = (
    ("volatibilidad", "volatilidad"),
    ("volatilibilidad", "volatilidad"),
    ("rentavilidad", "rentabilidad"),
    ("rentablidad", "rentabilidad"),
    ("drawdon", "drawdown"),
    ("drawndown", "drawdown"),
    ("drowndown", "drawdown"),
    ("correlacion", "correlación"),
    ("comparacion", "comparación"),
    ("historico", "histórico"),
)


def normalize_typos(text: str) -> str:
    """Corrige errores ortograficos comunes en texto ya en minusculas.

    Solo para uso interno de routing y deteccion. No usar para mostrar al usuario.
    """
    for wrong, correct in _TYPO_MAP:
        if wrong in text:
            text = text.replace(wrong, correct)
    return text


# Palabras que indican pregunta sobre una metrica concreta en el contexto activo.
_METRIC_COMPARISON_WORDS: tuple[str, ...] = (
    "volatilidad",
    "rentabilidad",
    "retorno",
    "rendimiento",
    "drawdown",
    "caida maxima",
    "caida",
    "mas rentable",
    "menos rentable",
    "mas volatil",
    "menos volatil",
    "mayor variacion",
    "mejor resultado",
    "peor resultado",
    "subido mas",
    "bajado mas",
    "mayor caida",
)


def is_metric_comparison_question(message: str) -> bool:
    """True si el mensaje pregunta por una metrica concreta de activos en contexto."""
    norm = normalize_typos(strip_accents(message.lower()))
    return any(w in norm for w in _METRIC_COMPARISON_WORDS)


def _detect_metric_type(message: str) -> str:
    """Detecta que tipo de metrica se consulta: volatility, return o drawdown."""
    norm = normalize_typos(strip_accents(message.lower()))
    if "drawdown" in norm or "caida" in norm or "peor" in norm:
        return "drawdown"
    if (
        "rentabilidad" in norm
        or "retorno" in norm
        or "rendimiento" in norm
        or "subido" in norm
        or "rentable" in norm
        or "bajado" in norm
    ):
        return "return"
    return "volatility"


@dataclass
class ConversationContext:
    """Contexto activo minimo para resolver referencias."""

    active_view: str | None = None
    active_assets: list[str] = field(default_factory=list)
    active_period: str | None = None


@dataclass
class ResolvedReference:
    """Resultado de interpretar un turno conversacional con contexto."""

    intent: str
    assets: list[str]
    period: str | None = None
    response_scope: ResponseScope = ResponseScope.answer_only
    chart_types: list[str] = field(default_factory=list)
    requires_clarification: bool = False
    clarification_question: str | None = None


# ---------------------------------------------------------------------------
# Vocabulario de referencias (normalizado sin acentos)
# ---------------------------------------------------------------------------

# Pronombres que refieren a TODOS los activos activos.
_ALL_REFS = (
    "ambas",
    "ambos",
    "las dos",
    "los dos",
    "las tres",
    "los tres",
    "estas empresas",
    "esas empresas",
    "estos activos",
    "esos activos",
    "todas",
    "todos ellos",
    "todas ellas",
)

# Pronombres singulares que refieren al activo activo (cuando hay uno).
_SINGULAR_REFS = (
    "compáralo",
    "comparalo",
    "compararlo",
    "compárala",
    "comparala",
    "añádelo",
    "anadelo",
    "agrégalo",
    "agregalo",
    "ponlo",
    "muéstramelo",
    "muestramelo",
    "hazlo",
    "lo mismo",
    " lo ",
    " la ",
    " ello",
    " este",
    " esta",
    " ese",
    " esa",
)

# Ordinales -> indice (0-based) en active_assets.
_ORDINALS = {
    "la primera": 0,
    "el primero": 0,
    "la primer": 0,
    "primera empresa": 0,
    "la segunda": 1,
    "el segundo": 1,
    "segunda empresa": 1,
    "la tercera": 2,
    "el tercero": 2,
    "la cuarta": 3,
}

_RISK_WORDS = ("riesgo", "riesgos", "peligro", "peligros", "que riesgo")

# Peticiones de explicacion breve tras una respuesta de metrica.
_EXPLANATION_REQUESTS: tuple[str, ...] = (
    "que significa",
    "qué significa",
    "que quiere decir",
    "qué quiere decir",
    "explicamelo",
    "explícamelo",
    "no lo entiendo",
    "no entiendo",
    "y eso que es",
    "y eso qué es",
    "eso es mucho",
    "es bueno o malo",
    "es malo",
    "es bueno",
    "como se interpreta",
    "cómo se interpreta",
    "que implica",
    "qué implica",
)


def is_explanation_request(message: str) -> bool:
    """True si el mensaje es una peticion de explicacion del ultimo concepto."""
    norm = strip_accents(message.lower().strip().rstrip("?").strip())
    return any(r in norm for r in _EXPLANATION_REQUESTS)


_CHART_NOUNS = (
    "grafic",
    "grafica",
    "de barras",
    "diagrama",
    "plotea",
    "dibuja",
    "visualiza",
)
_FULL_REPORT_PHRASES = (
    "informe completo",
    "informe detallado",
    "genera un informe",
    "genera el informe",
    "informe en profundidad",
)
_FULL_ANALYSIS_PHRASES = (
    "analiza en profundidad",
    "en profundidad",
    "analisis completo",
    "analisis profundo",
    "analizalo a fondo",
    "a fondo",
)


def is_risk_question(message: str) -> bool:
    """True si el mensaje pregunta por riesgos de un activo o activos."""
    norm = strip_accents(message.lower())
    return any(w in norm for w in _RISK_WORDS)


_ANALYSIS_WORDS = ("analiza", "analisis", "informe", "a fondo", "en profundidad")


def is_chart_request(message: str) -> bool:
    """True si el mensaje pide un grafico concreto (no un analisis completo)."""
    norm = strip_accents(message.lower())
    # Una peticion explicita de informe o analisis no es una peticion de grafico.
    if any(p in norm for p in _FULL_REPORT_PHRASES):
        return False
    if any(w in norm for w in _ANALYSIS_WORDS):
        return False
    return any(n in norm for n in _CHART_NOUNS)


def detect_response_scope(message: str) -> ResponseScope:
    """Profundidad minima de respuesta deducida del mensaje aislado."""
    norm = strip_accents(message.lower())
    if any(p in norm for p in _FULL_REPORT_PHRASES):
        return ResponseScope.full_report
    if any(p in norm for p in _FULL_ANALYSIS_PHRASES):
        return ResponseScope.full_analysis
    if is_chart_request(message):
        return ResponseScope.chart_only
    if is_risk_question(message):
        return ResponseScope.risks_only
    if any(w in norm for w in ("noticia", "novedades", "actualidad")):
        return ResponseScope.news_only
    _comp = ("compara", "comparalo", "comparala", " vs ", "frente a")
    if any(w in norm for w in _comp):
        return ResponseScope.comparison_summary
    if any(w in norm for w in ("como va", "como esta", "situacion")):
        return ResponseScope.overview_compact
    return ResponseScope.answer_only


def resolve_referenced_assets(message: str, active_assets: list[str]) -> list[str]:
    """Activos previos a los que refiere el mensaje via pronombres u ordinales.

    Devuelve una sublista (o copia) de `active_assets`. Lista vacia si el mensaje no
    contiene ninguna referencia reconocible al contexto.
    """
    if not active_assets:
        return []
    norm = strip_accents(message.lower())
    padded = f" {norm} "

    # Ordinales: "la primera", "la segunda"...
    referenced: list[str] = []
    for phrase, idx in _ORDINALS.items():
        if strip_accents(phrase) in norm and idx < len(active_assets):
            if active_assets[idx] not in referenced:
                referenced.append(active_assets[idx])
    if referenced:
        return referenced

    # Referencias a todos.
    if any(strip_accents(r) in padded for r in _ALL_REFS):
        return list(active_assets)

    # Referencias singulares (al activo activo). Solo aplican si hay exactamente uno
    # o si la operacion es claramente sobre "el primero" implicito.
    if any(strip_accents(r) in padded for r in _SINGULAR_REFS):
        return [active_assets[0]]

    return []


def resolve_conversation_references(
    message: str, context: ConversationContext
) -> ResolvedReference | None:
    """Interpreta un turno conversacional usando el contexto activo.

    Devuelve None si el mensaje no necesita el contexto (lo gestionara el flujo
    normal). En caso contrario, devuelve la intencion resuelta, los activos, el
    periodo y la profundidad de respuesta.
    """
    active = list(context.active_assets)
    if not active:
        return None

    norm = strip_accents(message.lower())
    referenced = resolve_referenced_assets(message, active)
    new_tickers = [t for t in extract_tickers(message, limit=10) if t not in active]
    period = extract_period(message) or context.active_period

    has_remove = any(
        w in norm for w in ("quita", "elimina", "retira", "saca", "quitar", "eliminar")
    )
    has_add = any(
        w in norm
        for w in ("anade", "agrega", "incluye", "suma", "anadir", "agregar", "anadelo")
    )

    # 0. Informe completo explicito sobre los activos referidos ("informe completo
    #    de ambas"): reutiliza el contexto en lugar de volver a pedir activos.
    if any(p in norm for p in _FULL_REPORT_PHRASES):
        targets = referenced or active
        if len(targets) >= 2:
            return ResolvedReference(
                intent="company_comparison",
                assets=targets,
                period=period,
                response_scope=ResponseScope.full_report,
            )
        return ResolvedReference(
            intent="company_analysis",
            assets=targets[:1],
            period=period,
            response_scope=ResponseScope.full_report,
        )

    # 1. Comparar riesgos de los activos referidos (o de todos).
    if is_risk_question(message):
        targets = referenced or active
        if len(targets) >= 2:
            return ResolvedReference(
                intent="compare_risks",
                assets=targets,
                period=period,
                response_scope=ResponseScope.risks_only,
            )
        # Riesgo de un activo concreto del contexto.
        target = targets or active[:1]
        return ResolvedReference(
            intent="risk_question",
            assets=target,
            period=period,
            response_scope=ResponseScope.risks_only,
        )

    # 2. Modificar la lista de activos (quita/anade) sobre una comparacion activa.
    if (has_remove or has_add) and context.active_view == "comparison":
        result = list(active)
        if has_remove:
            to_remove = extract_tickers(message, limit=10)
            result = [t for t in result if t not in to_remove]
        if has_add:
            for t in new_tickers:
                if t not in result:
                    result.append(t)
        return ResolvedReference(
            intent="company_comparison",
            assets=result,
            period=period,
            response_scope=ResponseScope.comparison_summary,
        )

    # 3. Comparacion pronominal: "comparalo con Microsoft".
    wants_comparison = any(
        w in norm for w in ("compara", "comparalo", "comparala", " vs ", "frente a")
    )
    if wants_comparison and (referenced or len(active) >= 1) and new_tickers:
        base = referenced or active[:1]
        combined: list[str] = []
        for t in base + new_tickers:
            if t not in combined:
                combined.append(t)
        if len(combined) >= 2:
            return ResolvedReference(
                intent="company_comparison",
                assets=combined,
                period=period,
                response_scope=ResponseScope.comparison_summary,
            )

    # 4. Peticion de grafico sobre el activo activo (sin nuevos tickers).
    requested_charts = extract_chart_types(message)
    if (
        (is_chart_request(message) or requested_charts)
        and not new_tickers
        and len(active) == 1
    ):
        return ResolvedReference(
            intent="chart_request",
            assets=active[:1],
            period=period,
            response_scope=ResponseScope.chart_only,
            chart_types=requested_charts or ["price_bar"],
        )

    # 5. Pregunta sobre metrica concreta de activos en comparacion activa.
    #    Acepta errores ortograficos (volatibilidad, rentavilidad, drawdon...).
    if context.active_view == "comparison" and is_metric_comparison_question(message):
        return ResolvedReference(
            intent="metric_from_comparison",
            assets=active,
            period=period,
            response_scope=ResponseScope.metrics_only,
            chart_types=[_detect_metric_type(message)],
        )

    return None
