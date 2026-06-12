"""Pagina de metodologia y limitaciones del sistema."""

import streamlit as st

from luzia_finance.utils.ui_styles import inject_css, render_hero

inject_css()

render_hero(
    "Metodología y limitaciones",
    "Descripción técnica del sistema LuzIA Finance · MVP de TFM universitario",
    dark=True,
)

st.divider()

with st.expander("Qué es LuzIA Finance", expanded=True):
    st.markdown(
        """
LuzIA Finance es un agente local de soporte a la decisión financiera, desarrollado como
trabajo de fin de máster (TFM) universitario. No es un producto comercial ni un servicio financiero.

El sistema combina tres fuentes de información:

1. **Datos de mercado estructurados:** precios históricos obtenidos vía yfinance / Yahoo Finance.
2. **Documentos financieros no estructurados:** recuperados mediante un pipeline RAG local.
3. **Métricas estadísticas de riesgo:** calculadas a partir de los precios históricos.

El objetivo es ayudar al analista a estructurar la información disponible, detectar riesgos
y reducir la carga mental del análisis preliminar. No sustituye al juicio humano ni a fuentes de
información auditadas.
"""
    )

with st.expander("Métricas de riesgo calculadas", expanded=False):
    st.markdown(
        """
Todas las métricas se calculan a partir de los precios de cierre históricos del periodo seleccionado.

| Métrica | Fórmula | Interpretación |
|---|---|---|
| Volatilidad anualizada | Desviación típica muestral de retornos diarios * sqrt(252) | Riesgo total del activo en el periodo |
| VaR histórico 95% (diario) | Percentil 5% de los retornos diarios (interpolación lineal) | Pérdida diaria máxima esperada con 95% de confianza |
| Drawdown máximo | Caída máxima desde el máximo histórico del periodo (pico a valle) | Peor caída sostenida en el periodo |
| Retorno medio anualizado | Media aritmética de retornos diarios * 252 | Rentabilidad media anualizada del periodo |

**Limitaciones de las métricas:**
- Se basan en datos históricos del periodo seleccionado.
- El VaR histórico asume que la distribución de retornos futuros es similar a la histórica.
- No se incluye VaR paramétrico (modelo normal), cuya validez es limitada cuando los retornos no son gaussianos.
- La volatilidad histórica no predice la futura.
"""
    )

with st.expander("Pipeline RAG (Recuperación documental)", expanded=False):
    st.markdown(
        """
El sistema RAG (Retrieval-Augmented Generation) recupera fragmentos de documentos financieros
relevantes para la consulta del usuario.

**Componentes:**
- **Modelo de embeddings:** `all-MiniLM-L6-v2` (sentence-transformers, ejecución local).
- **Base vectorial:** ChromaDB persistente en `data/embeddings/`.
- **Similitud:** coseno entre el embedding de la consulta y los embeddings de los chunks.
- **Chunking:** por párrafos, máximo 800 caracteres, con fragmentación forzada a 1200.
- **Recuperación:** top-5 fragmentos, con filtro opcional por ticker.

**Documentos disponibles:**
- AAPL, MSFT, GOOGL, TSLA — informes anuales sintéticos de 2023.

**Precisión@5 obtenida en evaluación:** 0.83 (sobre umbral mínimo de 0.70).

**Limitación crítica:** los documentos son sintéticos, creados específicamente para el TFM.
No representan información oficial de las empresas. No deben usarse para decisiones reales.
"""
    )

with st.expander("Generación de informe y LLM", expanded=False):
    st.markdown(
        """
El sistema puede generar un análisis narrativo usando un LLM externo (Groq / qwen3-32b).

**Cuando USE_LLM=false (modo por defecto):**
- El informe se genera mediante una plantilla Markdown estructurada.
- Todas las secciones se rellenan con datos calculados por el sistema.
- No se usa ningún servicio externo más allá de yfinance.

**Cuando USE_LLM=true:**
- El sistema envía al LLM: métricas calculadas, fragmentos RAG, pregunta del usuario.
- El LLM genera un análisis narrativo siguiendo reglas estrictas (sin inventar datos, sin recomendar operaciones).
- El texto generado pasa por un verificador que rechaza afirmaciones prohibidas.
- Si el LLM falla, el sistema usa la plantilla como fallback automático.

**Verificador de coherencia:**
- Filtra textos con menos de 200 caracteres.
- Detecta términos de recomendación financiera explícita: comprar, vender (infinitivo),
  recomendar, aconsejar, "deberías invertir".
- No bloquea el uso normal de verbos en contexto empresarial ("Apple vende productos").
"""
    )

with st.expander("Asistente contextual (chatbot)", expanded=False):
    st.markdown(
        """
El asistente responde preguntas sobre el informe activo usando como contexto:
- Los datos del activo analizado.
- Las métricas calculadas.
- Los fragmentos documentales recuperados por el RAG.
- El contenido del informe generado.
- Las limitaciones conocidas del sistema.

**Restricciones del asistente:**
- No usa conocimiento externo al contexto proporcionado.
- No recomienda operaciones financieras.
- Si no puede responder con el contexto disponible, lo indica explícitamente.

**Fallback sin LLM:**
- Cuando USE_LLM=false, el asistente responde preguntas básicas sobre métricas
  específicas usando coincidencia de palabras clave.
"""
    )

with st.expander("Limitaciones generales del sistema", expanded=False):
    st.info(
        """
- **Datos de mercado:** yfinance / Yahoo Finance. No auditados para uso profesional.
- **Documentos RAG:** sintéticos y no oficiales, creados para el TFM.
- **Sin datos fundamentales:** P/E, deuda, flujo de caja, etc. no están incluidos.
- **Sin datos macroeconómicos:** tipos de interés, inflación, etc. no están incluidos.
- **Sin eventos extraordinarios:** el sistema no contempla noticias ni eventos recientes.
- **Sin predicción de precios:** el sistema no realiza ninguna proyección futura.
- **Sin recomendación de inversión:** el sistema no recomienda comprar, vender ni mantener.
- **Uso académico:** este sistema es un prototipo de investigación universitaria.
"""
    )

with st.expander("Arquitectura agéntica (planner, tools, reviewer)", expanded=False):
    st.markdown(
        """
El asistente conversacional sigue un flujo controlado y auditable:

```
Usuario -> ConversationAgent -> PlannerAgent -> Plan validado (Pydantic)
        -> ToolRegistry cerrado -> ToolExecutor -> ReviewerAgent -> UI
```

- **ConversationAgent:** aplica el contexto de la sesión (informe, comparación,
  overview o screener activos) y resuelve seguimientos incrementales.
- **PlannerAgent:** reglas deterministas; nunca inventa ticker, periodo, universo,
  criterio ni cifras. Si falta un dato crítico, pide aclaración.
- **ToolRegistry cerrado:** solo se ejecutan herramientas registradas (resolver,
  precio, análisis, comparación, noticias, interpretación, overview, screener,
  gráficos). No hay ejecución de código arbitrario.
- **ToolExecutor:** ejecuta el plan, emite eventos de progreso reales y distingue
  fallo crítico (aborta) de no crítico (degrada y continúa).
- **ReviewerAgent:** validación determinista (sin LLM) que bloquea recomendaciones,
  predicciones de precio, citas inexistentes y la presentación de caché como tiempo real.

El LLM solo puede proponer interpretaciones prudentes sobre datos suministrados;
no ejecuta código, no accede libremente a internet y no decide operaciones.
"""
    )

with st.expander("Valoraciones de los usuarios (feedback local)", expanded=False):
    try:
        from luzia_finance.feedback.store import get_store

        _stats = get_store().stats()
        c1, c2, c3 = st.columns(3)
        c1.metric("Útiles", _stats["likes"])
        c2.metric("No útiles", _stats["dislikes"])
        c3.metric("Total", _stats["total"])
        st.caption(
            "Feedback almacenado localmente en SQLite (data/feedback.db). "
            "No se envía a ningún servicio externo."
        )
    except Exception:
        st.caption("Aún no hay valoraciones registradas.")

st.divider()
st.caption(
    "LuzIA Finance — MVP TFM universitario. "
    "No constituye asesoramiento financiero. "
    "Todos los datos son para fines académicos y demostrativos."
)
