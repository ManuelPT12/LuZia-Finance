"""Pagina de metodologia y limitaciones del sistema."""

import streamlit as st

from luzia_finance.utils.ui_styles import inject_css, render_hero

inject_css()

render_hero(
    "Metodologia y limitaciones",
    "Descripcion tecnica del sistema LuzIA Finance · MVP de TFM universitario",
    dark=True,
)

st.divider()

with st.expander("Que es LuzIA Finance", expanded=True):
    st.markdown(
        """
LuzIA Finance es un agente local de soporte a la decision financiera, desarrollado como
trabajo de fin de master (TFM) universitario. No es un producto comercial ni un servicio financiero.

El sistema combina tres fuentes de informacion:

1. **Datos de mercado estructurados:** precios historicos obtenidos via yfinance / Yahoo Finance.
2. **Documentos financieros no estructurados:** recuperados mediante un pipeline RAG local.
3. **Metricas estadisticas de riesgo:** calculadas a partir de los precios historicos.

El objetivo es ayudar al analista a estructurar la informacion disponible, detectar riesgos
y reducir la carga mental del analisis preliminar. No sustituye al juicio humano ni a fuentes de
informacion auditadas.
"""
    )

with st.expander("Metricas de riesgo calculadas", expanded=False):
    st.markdown(
        """
Todas las metricas se calculan a partir de los precios de cierre historicos del periodo seleccionado.

| Metrica | Formula | Interpretacion |
|---|---|---|
| Volatilidad anualizada | Desviacion tipica muestral de retornos diarios * sqrt(252) | Riesgo total del activo en el periodo |
| VaR historico 95% (diario) | Percentil 5% de los retornos diarios (interpolacion lineal) | Perdida diaria maxima esperada con 95% de confianza |
| Drawdown maximo | Caida maxima desde el maximo historico del periodo (pico a valle) | Peor caida sostenida en el periodo |
| Retorno medio anualizado | Media aritmetica de retornos diarios * 252 | Rentabilidad media anualizada del periodo |

**Limitaciones de las metricas:**
- Se basan en datos historicos del periodo seleccionado.
- El VaR historico asume que la distribucion de retornos futuros es similar a la historica.
- No se incluye VaR parametrico (modelo normal), cuya validez es limitada cuando los retornos no son gaussianos.
- La volatilidad historica no predice la futura.
"""
    )

with st.expander("Pipeline RAG (Recuperacion Documental)", expanded=False):
    st.markdown(
        """
El sistema RAG (Retrieval-Augmented Generation) recupera fragmentos de documentos financieros
relevantes para la consulta del usuario.

**Componentes:**
- **Modelo de embeddings:** `all-MiniLM-L6-v2` (sentence-transformers, ejecucion local).
- **Base vectorial:** ChromaDB persistente en `data/embeddings/`.
- **Similitud:** coseno entre el embedding de la consulta y los embeddings de los chunks.
- **Chunking:** por parrafos, maximo 800 caracteres, con fragmentacion forzada a 1200.
- **Recuperacion:** top-5 fragmentos, con filtro opcional por ticker.

**Documentos disponibles:**
- AAPL, MSFT, GOOGL, TSLA — informes anuales sinteticos de 2023.

**Precision@5 obtenida en evaluacion:** 0.83 (sobre umbral minimo de 0.70).

**Limitacion critica:** los documentos son sinteticos, creados especificamente para el TFM.
No representan informacion oficial de las empresas. No deben usarse para decisiones reales.
"""
    )

with st.expander("Generacion de informe y LLM", expanded=False):
    st.markdown(
        """
El sistema puede generar un analisis narrativo usando un LLM externo (Groq / qwen3-32b).

**Cuando USE_LLM=false (modo por defecto):**
- El informe se genera mediante una plantilla Markdown estructurada.
- Todas las secciones se rellenan con datos calculados por el sistema.
- No se usa ningun servicio externo mas alla de yfinance.

**Cuando USE_LLM=true:**
- El sistema envia al LLM: metricas calculadas, fragmentos RAG, pregunta del usuario.
- El LLM genera un analisis narrativo siguiendo reglas estrictas (sin inventar datos, sin recomendar operaciones).
- El texto generado pasa por un verificador que rechaza afirmaciones prohibidas.
- Si el LLM falla, el sistema usa la plantilla como fallback automatico.

**Verificador de coherencia:**
- Filtra textos con menos de 200 caracteres.
- Detecta terminos de recomendacion financiera explicita: comprar, vender (infinitivo),
  recomendar, aconsejar, "deberias invertir".
- No bloquea el uso normal de verbos en contexto empresarial ("Apple vende productos").
"""
    )

with st.expander("Asistente contextual (chatbot)", expanded=False):
    st.markdown(
        """
El asistente responde preguntas sobre el informe activo usando como contexto:
- Los datos del activo analizado.
- Las metricas calculadas.
- Los fragmentos documentales recuperados por el RAG.
- El contenido del informe generado.
- Las limitaciones conocidas del sistema.

**Restricciones del asistente:**
- No usa conocimiento externo al contexto proporcionado.
- No recomienda operaciones financieras.
- Si no puede responder con el contexto disponible, lo indica explicitamente.

**Fallback sin LLM:**
- Cuando USE_LLM=false, el asistente responde preguntas basicas sobre metricas
  especificas usando coincidencia de palabras clave.
"""
    )

with st.expander("Limitaciones generales del sistema", expanded=False):
    st.info(
        """
- **Datos de mercado:** yfinance / Yahoo Finance. No auditados para uso profesional.
- **Documentos RAG:** sinteticos y no oficiales, creados para el TFM.
- **Sin datos fundamentales:** P/E, deuda, flujo de caja, etc. no estan incluidos.
- **Sin datos macroeconomicos:** tipos de interes, inflacion, etc. no estan incluidos.
- **Sin eventos extraordinarios:** el sistema no contempla noticias ni eventos recientes.
- **Sin prediccion de precios:** el sistema no realiza ninguna proyeccion futura.
- **Sin recomendacion de inversion:** el sistema no recomienda comprar, vender ni mantener.
- **Uso academico:** este sistema es un prototipo de investigacion universitaria.
"""
    )

st.divider()
st.caption(
    "LuzIA Finance — MVP TFM universitario. "
    "No constituye asesoramiento financiero. "
    "Todos los datos son para fines academicos y demostrativos."
)
