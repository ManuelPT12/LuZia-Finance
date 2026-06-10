"""Orquesta la generacion del analisis narrativo via LLM.

Recibe datos ya calculados por el sistema. No contiene logica financiera.
"""

import logging
from pathlib import Path

from luzia_finance.analytics.metrics import RiskMetrics
from luzia_finance.core.resolver import AssetInfo
from luzia_finance.llm.base import LLMError, LLMProvider
from luzia_finance.llm.prompts import build_system_prompt, build_user_prompt
from luzia_finance.llm.report_verifier import verify_report
from luzia_finance.rag.schema import RetrievedFragment

logger = logging.getLogger(__name__)

_FALLBACK_NOTE = (
    "[Analisis narrativo no disponible: el LLM no pudo generar una respuesta valida. "
    "Consulta las secciones estructuradas del informe.]"
)


def generate_narrative(
    asset: AssetInfo,
    metrics: RiskMetrics,
    fragments: list[RetrievedFragment],
    chart_paths: dict[str, Path],
    question: str,
    period: str,
    provider: LLMProvider,
) -> str:
    """Genera el parrafo de analisis narrativo. Devuelve texto fallback si el LLM falla."""
    system = build_system_prompt()
    user = build_user_prompt(
        asset=asset,
        metrics=metrics,
        fragments=fragments,
        chart_paths=chart_paths,
        question=question,
        period=period,
    )

    try:
        text = provider.complete(system=system, user=user)
    except LLMError as exc:
        logger.warning("LLM no disponible: %s", exc)
        return _FALLBACK_NOTE

    if not verify_report(text):
        logger.warning("LLM output descartado por verificacion. Usando fallback.")
        return _FALLBACK_NOTE

    return text


def build_provider_from_config() -> LLMProvider | None:
    """Construye el proveedor LLM segun la configuracion. Devuelve None si esta desactivado."""
    from luzia_finance.config import GROQ_API_KEY, LLM_MODEL, LLM_PROVIDER, USE_LLM

    if not USE_LLM:
        return None

    if LLM_PROVIDER == "groq":
        from luzia_finance.llm.groq_provider import GroqProvider

        try:
            return GroqProvider(api_key=GROQ_API_KEY, model=LLM_MODEL)
        except LLMError as exc:
            logger.warning("No se pudo inicializar GroqProvider: %s", exc)
            return None

    logger.warning("Proveedor LLM desconocido: %s", LLM_PROVIDER)
    return None
