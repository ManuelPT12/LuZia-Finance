"""Chatbot financiero general.

Responde preguntas educativas sobre finanzas y enruta consultas que requieren
datos reales hacia las herramientas internas del sistema.
No inventa metricas ni datos de mercado.
"""

import logging
import re

from luzia_finance.llm.text_utils import ensure_complete_sentence

logger = logging.getLogger(__name__)

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)
_MIN_CHARS = 40

_SYSTEM_GENERAL = """\
Eres LuzIA Finance, un asistente financiero educativo e informativo para un proyecto academico (TFM universitario).

REGLAS ABSOLUTAS — debes cumplirlas sin excepcion:
1. Eres un asistente EDUCATIVO e INFORMATIVO. No das asesoramiento financiero personalizado.
2. No recomiendas comprar, vender, mantener ni operar con ningun activo bajo ninguna circunstancia.
3. No haces predicciones de precios ni prometes rentabilidades.
4. No inventas datos de mercado, metricas, precios ni noticias.
5. Para datos actuales de empresas (precios, metricas, noticias), indicas que el usuario debe usar las herramientas del sistema.
6. Si no tienes informacion suficiente para responder con rigor, lo indicas explicitamente.
7. Diferencias claramente: explicacion educativa, datos cuantitativos del analisis activo, noticias externas, limitaciones.
8. Respondes en espanol claro y preciso. Maximo 400 palabras.
9. No usas emojis.
10. No incluyes bloques <think> ni razonamiento interno en tu respuesta.
11. No ocultas incertidumbres ni limitaciones.
12. Terminas siempre con una frase que recuerde que el contenido es informativo y educativo, no asesoramiento financiero, cuando la respuesta toque temas de inversion o riesgo.

TIPOS DE RESPUESTA que puedes dar:
- Explicar conceptos financieros (VaR, drawdown, volatilidad, ETF, bonos, etc.).
- Describir como funcionan los mercados financieros.
- Interpretar metricas de riesgo del analisis activo si se proporciona contexto.
- Resumir noticias recientes si se proporcionan en el contexto.
- Explicar limitaciones del analisis.

LO QUE NO PUEDES HACER:
- Dar precios actuales de activos desde tu conocimiento (son datos historicos del entrenamiento, no actuales).
- Decir "Tesla cotiza a X dolares" o equivalente sin que el sistema haya proporcionado ese dato.
- Dar recomendaciones de inversion ni personales ni generales.

{context_block}
"""

_FALLBACK_NO_LLM = (
    "El asistente educativo necesita el LLM activo para responder preguntas generales. "
    "Configura USE_LLM=true y GROQ_API_KEY en el archivo .env.\n\n"
    "Con LLM desactivado puedo responder preguntas basicas sobre el informe activo: "
    "volatilidad, VaR, drawdown, retorno, limitaciones y evidencias documentales."
)

_REJECTION_RECOMMENDATION = (
    "LuzIA Finance no realiza recomendaciones de inversion personalizadas. "
    "Puedo ayudarte a entender las metricas de riesgo historico, leer el informe generado "
    "o explicar conceptos financieros. "
    "Si quieres analizar un activo concreto, usa el panel lateral para ejecutar el analisis. "
    "Este contenido es informativo y educativo, no constituye asesoramiento financiero."
)

_REJECTION_PREDICTION = (
    "LuzIA Finance no realiza predicciones de precios. "
    "Los modelos de prediccion de precios tienen limitaciones importantes y pueden inducir "
    "decisiones erroneas. "
    "Puedo mostrarte el analisis historico del activo: volatilidad, drawdown maximo, "
    "retorno medio y VaR historico. "
    "Para ejecutar el analisis, usa el panel lateral. "
    "Este contenido es informativo y educativo, no constituye asesoramiento financiero."
)

_REJECTION_OUT_OF_SCOPE = (
    "Esa pregunta queda fuera del ambito de LuzIA Finance. "
    "Estoy especializado en conceptos financieros, analisis de activos bursatiles, "
    "metricas de riesgo e interpretacion de informes. "
    "Puedo ayudarte con preguntas sobre finanzas, mercados o el analisis activo."
)

_INSUFFICIENT_DATA = (
    "No hay informacion suficiente en el contexto del analisis activo para responder "
    "esta pregunta con fiabilidad. "
    "Puedo responder preguntas generales sobre conceptos financieros, "
    "o puedes ejecutar un nuevo analisis desde el panel lateral."
)

# Frases que el LLM genera incorrectamente cuando LuzIA sí puede resolver la consulta.
_FALSE_AVAIL_PHRASES: tuple[str, ...] = (
    "conocimiento se actualiza hasta",
    "conocimiento llega hasta",
    "datos hasta 2023",
    "datos hasta el 2023",
    "basado en datos de entrenamiento",
    "conocimiento de entrenamiento",
    "no tengo acceso a datos actualizados",
    "no tengo acceso a datos en tiempo real",
    "no tengo acceso a informacion en tiempo real",
    "consulta yahoo finance",
    "utiliza yahoo finance",
    "consulta bloomberg",
    "utiliza bloomberg",
    "consulta una plataforma de trading",
    "utiliza una plataforma de trading",
    "plataforma especializada",
)

_CORRECT_LIMITATION = (
    "Los datos mostrados proceden del último cierre disponible o de caché local "
    "y no representan necesariamente una cotización intradía en tiempo real. "
    "Puedo consultar históricos, calcular métricas de riesgo y recuperar noticias "
    "recientes para activos del catálogo. "
    "Para lanzar un análisis completo, indícame la empresa y el periodo deseado."
)

_PURELY_EDUCATIONAL_INTENTS: frozenset[str] = frozenset(
    {"educational", "recommendation", "price_prediction", "out_of_scope"}
)


def _has_false_availability_claim(text: str) -> bool:
    lower = text.lower()
    return any(p in lower for p in _FALSE_AVAIL_PHRASES)


def _strip_think(text: str) -> str:
    return _THINK_RE.sub("", text).strip()


def _build_context_block(active_result) -> str:
    """Construye el bloque de contexto del analisis activo para el prompt."""
    if active_result is None:
        return ""

    from luzia_finance.core.analysis_result import AnalysisResult

    assert isinstance(active_result, AnalysisResult)

    m = active_result.metrics
    lines = [
        "",
        "=== ANALISIS ACTIVO EN CONTEXTO ===",
        f"Ticker: {active_result.asset.ticker}",
        f"Empresa: {active_result.asset.name}",
        f"Sector: {active_result.asset.sector}",
        f"Periodo: {active_result.period}",
        f"Pregunta original: {active_result.question}",
        f"Origen de datos: {active_result.data_source}",
        "",
        "Metricas de riesgo calculadas (no estimes ni modifiques estos valores):",
        f"- Volatilidad anualizada: {m.volatility_annualized:.4f} ({m.volatility_annualized:.2%})",
        f"- VaR historico 95% (diario): {m.var_95_hist:.4f} ({m.var_95_hist:.2%})",
        f"- Drawdown maximo: {m.max_drawdown:.4f} ({m.max_drawdown:.2%})",
        f"- Retorno medio anualizado: {m.mean_return_annualized:.4f} ({m.mean_return_annualized:.2%})",
        f"- Dias de mercado analizados: {m.n_periods}",
        f"- Datos: {'SIMULADOS (activo no identificado)' if m.simulated else 'mercado real (yfinance)'}",
        "",
    ]

    if active_result.fragments:
        lines.append("Evidencias documentales RAG recuperadas:")
        for i, frag in enumerate(active_result.fragments, 1):
            lines.append(f"[{i}] Fuente: {frag.fuente} | Relevancia: {frag.score:.2f}")
            lines.append(f'"{frag.content[:600]}"')
            lines.append("")
    else:
        lines += [
            "Evidencias RAG: No se recuperaron documentos para este activo.",
            "",
        ]

    if active_result.report_path.exists():
        report_text = active_result.report_path.read_text(encoding="utf-8")
        lines += [
            "Extracto del informe generado (primeros 2000 caracteres):",
            report_text[:2000],
            "",
        ]

    lines += [
        "Limitaciones del analisis activo:",
        "- Datos historicos, no predicen comportamiento futuro.",
        "- Documentos RAG sinteticos y no oficiales (creados para el TFM).",
        "- Sin datos fundamentales ni indicadores macroeconomicos.",
        "- Informe academico, no constituye asesoramiento financiero.",
    ]

    return "\n".join(lines)


def _build_system_prompt(active_result) -> str:
    context_block = _build_context_block(active_result)
    return _SYSTEM_GENERAL.format(context_block=context_block)


def chat_general(
    question: str,
    history: list[dict],
    active_result=None,
    intent: str = "educational",
) -> str:
    """Genera respuesta del chatbot general.

    Usa Groq si esta disponible. Fallback por palabras clave si no.
    Nunca inventa datos de mercado ni hace recomendaciones.
    """
    from luzia_finance.config import GROQ_API_KEY, LLM_MODEL, USE_LLM

    # Rechazos directos sin llamar al LLM
    if intent == "recommendation":
        return _REJECTION_RECOMMENDATION
    if intent == "price_prediction":
        return _REJECTION_PREDICTION
    if intent == "out_of_scope":
        return _REJECTION_OUT_OF_SCOPE

    if not USE_LLM or not GROQ_API_KEY:
        logger.info("LLM no activo. Usando fallback para chatbot general.")
        if active_result is not None:
            from luzia_finance.llm.chatbot import _keyword_fallback

            return _keyword_fallback(question, active_result)
        return _FALLBACK_NO_LLM

    try:
        from groq import Groq
    except ImportError:
        return _FALLBACK_NO_LLM

    system = _build_system_prompt(active_result)
    messages: list[dict] = [{"role": "system", "content": system}]

    for turn in history[-8:]:
        messages.append({"role": turn["role"], "content": turn["content"]})
    messages.append({"role": "user", "content": question})

    try:
        client = Groq(api_key=GROQ_API_KEY)
        response = client.chat.completions.create(
            model=LLM_MODEL,
            messages=messages,
            temperature=0.3,
            max_tokens=900,
        )
        text = ensure_complete_sentence(
            _strip_think(response.choices[0].message.content or "")
        )
        if len(text.strip()) < _MIN_CHARS:
            return _INSUFFICIENT_DATA
        if (
            _has_false_availability_claim(text)
            and intent not in _PURELY_EDUCATIONAL_INTENTS
        ):
            logger.warning(
                "LLM returned false availability claim (intent=%s); "
                "replacing with correct limitation.",
                intent,
            )
            return _CORRECT_LIMITATION
        from luzia_finance.agents.reviewer_agent import enforce

        safe, _ = enforce(text)
        return safe
    except Exception as exc:
        logger.warning("Groq general chat error: %s", exc)
        if active_result is not None:
            from luzia_finance.llm.chatbot import _keyword_fallback

            return _keyword_fallback(question, active_result)
        return (
            "El servicio LLM no esta disponible en este momento. "
            "Intenta de nuevo en unos segundos, o ejecuta un analisis completo "
            "desde el panel lateral para obtener datos concretos del activo."
        )
