"""ReviewerAgent: validacion determinista de las respuestas antes de mostrarlas.

No usa LLM: aplica reglas explicitas para detectar recomendaciones de inversion,
predicciones de precio, citas inexistentes y la presentacion de datos cacheados
como tiempo real. Si una respuesta no supera la revision, se degrada a una salida
segura (corrected_answer) y el llamador decide como presentarla.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from luzia_finance.agents.schemas import ReviewerResult

logger = logging.getLogger(__name__)

# Recomendaciones de inversion (comprar / vender / mantener / asignar).
_FORBIDDEN_ADVICE = [
    r"\bdeberias?\s+(comprar|vender|mantener|invertir)\b",
    r"\bte\s+recomiendo\s+(comprar|vender|invertir|mantener)\b",
    r"\brecomiendo\s+(comprar|vender|invertir)\b",
    r"\bcompra\s+(ahora|ya|esta\s+accion|este\s+activo)\b",
    r"\bvende\s+(ahora|ya|tus\s+acciones)\b",
    r"\binvierte\s+(el|un)\s+\d+\s*%",
    r"\bpon\s+(el|un)\s+\d+\s*%\s+en\b",
    r"\besta\s+cartera\s+es\s+la\s+mejor\b",
    r"\belige\s+este\s+(etf|activo|fondo)\b",
    r"\bes\s+buen\s+momento\s+para\s+(comprar|vender)\b",
    r"\bte\s+hara\s+(rico|ganar\s+dinero)\b",
    # Recomendaciones especificas de materias primas y ETFs proxy indexados.
    r"\bcompra\s+(oro|plata|petroleo|petróleo|gas|cobre|brent|wti)\b",
    r"\bcompra\s+(spy|voo|qqq|vt|vti|vea|iemg)\b",
    r"\b(te\s+recomiendo|recomiendo|deberias?)\s+(comprar\s+)?(oro|plata|petroleo|petróleo|cobre|gas\s+natural)\b",
    r"\b(mejor|elige)\s+(etf|fondo\s+indexado)\b",
    r"\binvierte\s+(en\s+)?(oro|plata|petroleo|petróleo|cobre|gas)\b",
]

# Predicciones de precio / promesas de rentabilidad.
_PRICE_PREDICTION = [
    r"\bva\s+a\s+(subir|bajar|valer|costar|duplicar|dispararse|caer)\b",
    r"\b(el\s+)?(oro|petroleo|petróleo|gas|cobre|plata)\s+va\s+a\s+(subir|bajar|caer|dispararse)\b",
    r"\bel\s+precio\s+(subira|bajara|alcanzara|llegara)\b",
    r"\bseguro\s+que\s+(sube|baja|gana)\b",
    r"\bgarantiza(do|da)?\b",
    r"\brentabilidad\s+asegurada\b",
    r"\bvaldra\s+\d",
    r"\bel\s+ano\s+que\s+viene\s+valdra\b",
]

# Afirmaciones de tiempo real sobre datos que son ultimo cierre / cache.
_REALTIME_CLAIM = [
    r"\bcotizacion\s+en\s+tiempo\s+real\b",
    r"\bprecio\s+en\s+vivo\b",
    r"\bprecio\s+en\s+tiempo\s+real\b",
    r"\bcotizacion\s+intradia\b",
]

_CITE_RE = re.compile(r"\[([A-Z]+_\d{2,})\]")

# Frase de descargo aceptable (cualquiera basta).
_DISCLAIMER_HINTS = (
    "no constituye asesoramiento",
    "no constituye una recomendacion",
    "no es una recomendacion",
    "rentabilidades pasadas",
    "seleccion informativa",
    "fines educativos",
    "no predice",
)

_SAFE_FALLBACK = (
    "He preparado la informacion solicitada, pero he retirado parte de la "
    "redaccion automatica porque no cumplia las normas de prudencia (sin "
    "recomendaciones personalizadas ni predicciones). Consulta los datos "
    "historicos, las metricas de riesgo y las limitaciones del panel para "
    "investigar las opciones con mas contexto."
)


@dataclass
class ReviewContext:
    """Contexto para la revision."""

    allowed_citations: frozenset[str] = frozenset()
    requires_disclaimer: bool = False
    is_cache_or_close: bool = False


# Prefijos de negacion que convierten una aparente prediccion en explicacion educativa.
_NEGATION_WINDOW = 60  # caracteres antes del match que se comprueban


def _is_negated(text: str, match_start: int) -> bool:
    """True si el match esta precedido por una negacion explicita."""
    _NEG = (
        "no significa",
        "no quiere decir",
        "no implica",
        "no predice",
        "no permite predecir",
        "no garantiza",
        "no necesariamente",
    )
    window = text[max(0, match_start - _NEGATION_WINDOW) : match_start].lower()
    return any(n in window for n in _NEG)


def _find(patterns: list[str], text: str) -> list[str]:
    found: list[str] = []
    for pat in patterns:
        m = re.search(pat, text)
        if m and not _is_negated(text, m.start()):
            found.append(m.group(0))
    return found


def review_answer(text: str, context: ReviewContext | None = None) -> ReviewerResult:
    """Revisa una respuesta y devuelve un ReviewerResult determinista."""
    ctx = context or ReviewContext()
    lower = (text or "").lower()

    forbidden = _find(_FORBIDDEN_ADVICE, lower)
    predictions = _find(_PRICE_PREDICTION, lower)
    realtime = _find(_REALTIME_CLAIM, lower) if ctx.is_cache_or_close else []

    source_mismatches: list[str] = []
    if ctx.allowed_citations:
        cited = set(_CITE_RE.findall(text or ""))
        invalid = cited - set(ctx.allowed_citations)
        source_mismatches = [f"cita inexistente: {c}" for c in sorted(invalid)]

    missing_disclaimers: list[str] = []
    if ctx.requires_disclaimer and not any(h in lower for h in _DISCLAIMER_HINTS):
        missing_disclaimers.append("falta descargo de responsabilidad")

    issues: list[str] = []
    issues += [f"recomendacion: {x}" for x in forbidden]
    issues += [f"prediccion: {x}" for x in predictions]
    issues += [f"tiempo real sobre dato cacheado: {x}" for x in realtime]
    issues += source_mismatches

    # La falta de descargo no bloquea por si sola (los paneles lo anaden), pero las
    # recomendaciones, predicciones, citas falsas o falso tiempo real si bloquean.
    approved = not (forbidden or predictions or realtime or source_mismatches)

    corrected = "" if approved else _SAFE_FALLBACK
    if not approved:
        logger.warning("ReviewerAgent rechazo una respuesta: %s", issues)

    return ReviewerResult(
        approved=approved,
        issues=issues,
        missing_disclaimers=missing_disclaimers,
        unsupported_claims=[],
        forbidden_advice=[f"recomendacion: {x}" for x in forbidden]
        + [f"prediccion: {x}" for x in predictions],
        source_mismatches=source_mismatches,
        corrected_answer=corrected,
    )


def enforce(
    text: str, context: ReviewContext | None = None
) -> tuple[str, ReviewerResult]:
    """Devuelve (texto_seguro, review). Si no se aprueba, degrada al fallback."""
    review = review_answer(text, context)
    if review.approved:
        return text, review
    return review.corrected_answer or _SAFE_FALLBACK, review
