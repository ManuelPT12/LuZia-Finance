"""Asistente contextual del informe. Usa el LLM solo con los datos del AnalysisResult activo."""

import logging
import re

from luzia_finance.llm.text_utils import ensure_complete_sentence

logger = logging.getLogger(__name__)

_SYSTEM_TEMPLATE = """\
Eres un asistente de analisis financiero para un proyecto academico (TFM universitario).
Tu funcion es responder preguntas EXCLUSIVAMENTE a partir del informe y los datos proporcionados.

REGLAS ABSOLUTAS — debes cumplirlas sin excepcion:
1. Responde SOLO con la informacion del contexto que recibes. Nada de conocimiento externo.
2. No calcules ni estimes valores no incluidos en el contexto.
3. No recomiendes comprar, vender, mantener ni operar con activos.
4. No des asesoramiento financiero de ningun tipo.
5. Si usas evidencias documentales, cita la fuente: (Fuente: nombre_archivo).
6. Si no puedes responder con el contexto, di exactamente:
   "No hay informacion suficiente en el informe generado para responder con fiabilidad."
7. No uses emojis.
8. Responde en espanol. Maximo 350 palabras.
9. No incluyas bloques <think> en tu respuesta.

{context}
"""

_FALLBACK_INSUFICIENTE = "No hay informacion suficiente en el informe generado para responder con fiabilidad."
_MIN_CHARS = 40


def _strip_think(text: str) -> str:
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def _build_context(result) -> str:
    """Construye el bloque de contexto inyectado en el system prompt."""
    from luzia_finance.core.analysis_result import (
        AnalysisResult,  # evitar importacion circular
    )

    assert isinstance(result, AnalysisResult)
    m = result.metrics
    lines = [
        "=== DATOS DEL ANALISIS ACTIVO ===",
        f"Ticker: {result.asset.ticker}",
        f"Empresa: {result.asset.name}",
        f"Sector: {result.asset.sector}",
        f"Periodo analizado: {result.period}",
        f"Pregunta original del usuario: {result.question}",
        f"Origen de datos: {result.data_source}",
        "",
        "=== METRICAS DE RIESGO ===",
        f"Volatilidad anualizada: {m.volatility_annualized:.4f} ({m.volatility_annualized:.2%})",
        f"VaR historico 95% (diario): {m.var_95_hist:.4f} ({m.var_95_hist:.2%})",
        f"Drawdown maximo: {m.max_drawdown:.4f} ({m.max_drawdown:.2%})",
        f"Retorno medio anualizado: {m.mean_return_annualized:.4f} ({m.mean_return_annualized:.2%})",
        f"Dias de mercado analizados: {m.n_periods}",
        f"Datos: {'simulados' if m.simulated else 'mercado real (yfinance)'}",
        "",
        "=== NIVEL DE CONFIANZA ===",
        "Medio" if result.asset.status.value == "full" else "Bajo",
        "",
    ]

    if result.fragments:
        lines.append("=== EVIDENCIAS DOCUMENTALES (RAG) ===")
        for i, frag in enumerate(result.fragments, 1):
            lines.append(
                f"[{i}] Fuente: {frag.fuente} | Empresa: {frag.empresa} "
                f"| Relevancia: {frag.score:.2f}"
            )
            lines.append(f'"{frag.content[:700]}"')
            lines.append("")
    else:
        lines += [
            "=== EVIDENCIAS DOCUMENTALES ===",
            "No se recuperaron documentos para este activo en la base documental local.",
            "",
        ]

    lines += [
        "=== LIMITACIONES DEL ANALISIS ===",
        "- Los datos de mercado son historicos y no predicen comportamiento futuro.",
        "- Los documentos RAG son sinteticos y no oficiales (creados para el TFM).",
        "- No se incluyen datos fundamentales ni indicadores macroeconomicos.",
        "- El analisis no contempla eventos extraordinarios ni riesgos geopoliticos.",
        "- Este analisis es academico y no constituye asesoramiento financiero.",
        "",
    ]

    if result.report_path.exists():
        report_text = result.report_path.read_text(encoding="utf-8")
        _MAX_REPORT = 4000
        if len(report_text) > _MAX_REPORT:
            cut = report_text[:_MAX_REPORT]
            last_para = cut.rfind("\n\n")
            if last_para > _MAX_REPORT // 2:
                cut = cut[:last_para]
            excerpt = cut
            truncated = True
        else:
            excerpt = report_text
            truncated = False
        lines += ["=== EXTRACTO DEL INFORME GENERADO ===", excerpt]
        if truncated:
            lines.append("[... informe truncado ...]")

    return "\n".join(lines)


def build_system_prompt(result) -> str:
    context = _build_context(result)
    return _SYSTEM_TEMPLATE.format(context=context)


def chat(
    question: str,
    history: list[dict],
    result,
) -> str:
    """Genera respuesta del asistente. Usa Groq si esta disponible; fallback si no."""
    from luzia_finance.config import GROQ_API_KEY, LLM_MODEL, USE_LLM

    if not USE_LLM or not GROQ_API_KEY:
        logger.info("LLM no activo. Usando fallback para chatbot.")
        return _keyword_fallback(question, result)

    try:
        from groq import Groq
    except ImportError:
        return _keyword_fallback(question, result)

    system = build_system_prompt(result)
    messages: list[dict] = [{"role": "system", "content": system}]

    for turn in history[-8:]:
        messages.append({"role": turn["role"], "content": turn["content"]})
    messages.append({"role": "user", "content": question})

    try:
        client = Groq(api_key=GROQ_API_KEY)
        response = client.chat.completions.create(
            model=LLM_MODEL,
            messages=messages,
            temperature=0.2,
            max_tokens=900,
        )
        text = ensure_complete_sentence(
            _strip_think(response.choices[0].message.content or "")
        )
        if len(text.strip()) < _MIN_CHARS:
            return _FALLBACK_INSUFICIENTE
        from luzia_finance.agents.reviewer_agent import enforce

        safe, _ = enforce(text)
        return safe
    except Exception as exc:
        logger.warning("Groq chat error: %s", exc)
        return _keyword_fallback(question, result)


_OUT_OF_SCOPE: frozenset[str] = frozenset(
    {
        # Predicciones de precio
        "precio el mes",
        "precio el ano",
        "cuanto valdr",
        "cuanto llegar",
        "cuanto subir",
        "cuanto bajar",
        "que precio tendra",
        "que precio tendran",
        "precio futuro",
        "precio en el futuro",
        "el mes que viene",
        "el ano que viene",
        # Recomendaciones explicitas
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
        # Activos y temas ajenos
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
        "politicas",
        "gobierno",
        "presidente",
        "guerra",
        "conflicto belico",
        "futbol",
        "deporte",
        "receta",
        "cocina",
        # Opiniones generales
        "que opinas de",
        "qué opinas de",
        "que piensas de",
        "qué piensas de",
        "que te parece",
        "qué te parece",
    }
)

_REJECTION_MSG = (
    "No puedo responder a esa pregunta con fiabilidad porque queda fuera del "
    "alcance del informe activo. "
    "LuzIA Finance no realiza predicciones ni recomendaciones de inversion."
)


def _keyword_fallback(question: str, result) -> str:
    """Respuesta basica sin LLM usando coincidencia de palabras clave en el contexto."""
    q = question.lower()
    m = result.metrics

    # Rechazo explicito de preguntas fuera de alcance
    if any(kw in q for kw in _OUT_OF_SCOPE):
        return _REJECTION_MSG

    if any(w in q for w in ["volatilidad", "volatility", "riesgo volatil"]):
        level = (
            "alto"
            if m.volatility_annualized >= 0.35
            else "moderado"
            if m.volatility_annualized >= 0.20
            else "bajo"
        )
        return (
            f"La volatilidad anualizada de {result.asset.ticker} en el periodo {result.period} "
            f"es {m.volatility_annualized:.2%}. El nivel de riesgo por volatilidad se considera {level}. "
            f"(Respuesta automatica — activa USE_LLM=true para analisis detallado.)"
        )

    if any(
        w in q for w in ["var", "value at risk", "perdida maxima", "perdida esperada"]
    ):
        return (
            f"El VaR historico al 95% de {result.asset.ticker} es {m.var_95_hist:.2%} diario. "
            f"En condiciones normales, la perdida diaria maxima esperada al 95% de confianza "
            f"es {m.var_95_hist:.2%}. "
            f"(Respuesta automatica — activa USE_LLM=true para interpretacion detallada.)"
        )

    if any(w in q for w in ["drawdown", "caida maxima", "caida historica"]):
        return (
            f"El drawdown maximo de {result.asset.ticker} en el periodo {result.period} "
            f"fue {m.max_drawdown:.2%}, la mayor caida desde un maximo historico en ese periodo."
        )

    if any(w in q for w in ["retorno", "rendimiento", "return", "rentabilidad"]):
        return (
            f"El retorno medio anualizado de {result.asset.ticker} en el periodo {result.period} "
            f"es {m.mean_return_annualized:.2%}, basado en {m.n_periods} dias de mercado."
        )

    if any(w in q for w in ["limitacion", "limitaciones", "sesgo", "restriccion"]):
        return (
            "Limitaciones principales:\n"
            "- Datos historicos, no predicen comportamiento futuro.\n"
            "- Documentos RAG sinteticos y no oficiales.\n"
            "- Sin datos fundamentales ni indicadores macroeconomicos.\n"
            "- Sin contemplar eventos extraordinarios ni riesgos geopoliticos.\n"
            "- Informe academico, no constituye asesoramiento financiero."
        )

    if any(w in q for w in ["evidencia", "documento", "fuente", "rag", "fragmento"]):
        if result.fragments:
            sources = ", ".join(f.fuente for f in result.fragments[:3])
            return (
                f"Se recuperaron {len(result.fragments)} fragmentos documentales. "
                f"Fuentes: {sources}. "
                f"Consulta la seccion 'Evidencias documentales' del informe para el detalle."
            )
        return "No se recuperaron evidencias documentales para este activo en la base local."

    if any(w in q for w in ["riesgo", "nivel", "moderado", "alto", "bajo"]):
        vol = m.volatility_annualized
        level = "alto" if vol >= 0.35 else "moderado" if vol >= 0.20 else "bajo"
        return (
            f"El nivel de riesgo de {result.asset.ticker} se considera {level}, "
            f"basado en una volatilidad anualizada de {vol:.2%} y un drawdown maximo de {m.max_drawdown:.2%}. "
            f"Para una explicacion detallada, activa USE_LLM=true."
        )

    return (
        "El asistente necesita el LLM activo para responder preguntas complejas. "
        "Configura USE_LLM=true y GROQ_API_KEY en el archivo .env.\n\n"
        "Preguntas que puedo responder sin LLM: volatilidad, VaR, drawdown, "
        "retorno, limitaciones, evidencias documentales, nivel de riesgo."
    )
