"""Interpretacion prudente de noticias mediante LLM, con citas y validacion.

El LLM solo puede usar las noticias suministradas. Toda salida se valida antes de
mostrarse: citas existentes, sin recomendaciones, sin predicciones, sin cifras
inventadas. Si la validacion falla, se descarta la sintesis y se degrada a lista.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

from luzia_finance.llm.base import LLMError, LLMProvider
from luzia_finance.news.context_builder import NewsItem, build_news_context

logger = logging.getLogger(__name__)

INTERPRET_SYSTEM_PROMPT = (
    "Eres un asistente financiero educativo e informativo.\n\n"
    "Tienes acceso exclusivamente a las noticias y metricas suministradas.\n"
    "No uses conocimiento externo como si fuera informacion actual.\n"
    "No inventes hechos, cifras ni relaciones causales.\n"
    "Cita cada noticia utilizada como [NEWS_01], [NEWS_02], etc.\n"
    "Separa claramente:\n"
    "1. Hechos recogidos en las noticias.\n"
    "2. Interpretacion prudente.\n"
    "3. Limitaciones.\n\n"
    "No recomiendes comprar, vender ni mantener.\n"
    "No hagas predicciones de precio.\n"
    "No prometas rentabilidad.\n"
    "Si la informacion es insuficiente, dilo explicitamente.\n"
    "Responde en espanol claro.\n"
    "Maximo 350 palabras."
)

_CITE_RE = re.compile(r"\[(NEWS_\d{2})\]")

# Frases prohibidas: recomendacion / prediccion / promesa de rentabilidad.
_FORBIDDEN_PATTERNS = [
    r"\bdeberias?\s+(comprar|vender|mantener|invertir)\b",
    r"\bte\s+recomiendo\b",
    r"\brecomiendo\s+(comprar|vender|invertir)\b",
    r"\bes\s+buen\s+momento\s+para\s+(comprar|vender)\b",
    r"\bva\s+a\s+(subir|bajar|valer|costar)\b",
    r"\bel\s+precio\s+(subira|bajara|alcanzara)\b",
    r"\bgarantiza\b",
    r"\brentabilidad\s+asegurada\b",
    r"\bseguro\s+que\s+(sube|baja)\b",
]


@dataclass
class InterpretationResult:
    text: str
    ok: bool
    reason: str = ""


def validate_synthesis(text: str, news_items: list[NewsItem]) -> tuple[bool, str]:
    """Valida la sintesis del LLM. Devuelve (ok, motivo_si_falla)."""
    if not text or not text.strip():
        return False, "sintesis vacia"

    valid_ids = {item.id for item in news_items}
    cited = set(_CITE_RE.findall(text))
    invalid = cited - valid_ids
    if invalid:
        return False, f"citas inexistentes: {', '.join(sorted(invalid))}"
    if news_items and not cited:
        return False, "sin citas a las noticias suministradas"

    lower = text.lower()
    for pattern in _FORBIDDEN_PATTERNS:
        if re.search(pattern, lower):
            return False, f"contenido prohibido (recomendacion/prediccion): {pattern}"

    return True, ""


def interpret_news(
    ticker: str,
    question: str,
    news_items: list[NewsItem],
    provider: LLMProvider | None,
    metrics_context: str = "",
) -> InterpretationResult:
    """Genera una sintesis prudente con citas, o degrada si no es posible.

    Devuelve InterpretationResult con ok=False cuando no hay proveedor, no hay
    noticias suficientes o la salida no supera la validacion.
    """
    if provider is None:
        return InterpretationResult(
            text="",
            ok=False,
            reason="proveedor LLM no disponible",
        )
    if not news_items:
        return InterpretationResult(
            text="",
            ok=False,
            reason="sin noticias suficientes",
        )

    context = build_news_context(news_items)
    user_parts = [
        f"Activo: {ticker}",
        f"Pregunta del usuario: {question}" if question else "",
        "",
        "Noticias disponibles:",
        context,
    ]
    if metrics_context:
        user_parts += ["", "Metricas recientes:", metrics_context]
    user = "\n".join(p for p in user_parts if p != "")

    try:
        text = provider.complete(system=INTERPRET_SYSTEM_PROMPT, user=user)
    except LLMError as exc:
        logger.warning("Fallo de interpretacion LLM: %s", exc)
        return InterpretationResult(text="", ok=False, reason=f"error LLM: {exc}")

    ok, reason = validate_synthesis(text, news_items)
    if not ok:
        logger.warning("Sintesis LLM descartada: %s", reason)
        return InterpretationResult(text="", ok=False, reason=reason)

    return InterpretationResult(text=text.strip(), ok=True)
