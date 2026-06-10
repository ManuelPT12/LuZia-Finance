"""Verificacion minima del texto generado por el LLM."""

import logging
import re

logger = logging.getLogger(__name__)

_MIN_CHARS = 200
_FORBIDDEN = re.compile(
    r"\b(comprar|vender|venda|comprad|recomiend[ao]|aconsej[ao]|deberias\s+invertir)\b",
    re.IGNORECASE,
)


def verify_report(text: str) -> bool:
    """Devuelve True si el texto es aceptable para incluir en el informe."""
    text = text.strip()

    if len(text) < _MIN_CHARS:
        logger.warning("LLM output demasiado corto (%d chars). Descartado.", len(text))
        return False

    match = _FORBIDDEN.search(text)
    if match:
        logger.warning(
            "LLM output contiene termino prohibido '%s'. Descartado.", match.group()
        )
        return False

    return True
