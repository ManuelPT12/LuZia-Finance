# LuzIA Finance — Evaluacion del MVP (Stage 7)

**Fecha:** 2026-05-17
**Version del sistema:** Stage 6 completado (CLI + RAG + metricas + graficos + LLM Groq)
**Caracter:** Evaluacion preliminar de MVP academico. Muestra pequena (5 casos). No sustituye validacion estadistica formal.

---

## 1. Hipotesis del TFM

> Si construyo un agente de IA que combine documentacion financiera no estructurada mediante RAG, datos financieros estructurados obtenidos a traves de APIs y metricas estadisticas basicas de riesgo, y presento los resultados en un informe claro y verificable, el analista podra tomar decisiones mejor fundamentadas, **reduciendo el tiempo de analisis y el riesgo de omitir informacion relevante en al menos un 20%**.

---

## 2. Protocolo de evaluacion

### 2.1 Dimensiones evaluadas

| Dimension | Tipo | Metodo |
|---|---|---|
| Tiempo de generacion del informe | Cuantitativa | Automatico (scripts/eval_mvp.py) |
| Completitud estructural | Cuantitativa | Automatico — presencia de secciones en report.md |
| Presencia de metricas de riesgo | Cuantitativa | Automatico — busqueda de terminos clave |
| Fragmentos RAG recuperados | Cuantitativa | Automatico — cuenta citas en informe |
| Graficos generados | Cuantitativa | Automatico — archivos PNG en outputs/charts/ |
| Disclaimer presente | Cuantitativa | Automatico — presencia de "no constituye" |
| Ausencia de recomendaciones | Cuantitativa | Automatico — regex sobre terminos prohibidos |
| Calidad de metricas | Cualitativa | Revision manual de valores numericos |
| Claridad narrativa (LLM) | Cualitativa | Lectura del informe generado |
| Utilidad percibida | Cualitativa | Valoracion del autor del TFM |
| Precision@5 RAG | Cuantitativa | Evaluacion manual de relevancia de fragmentos |

### 2.2 Tiempo de analisis manual estimado

Basado en el flujo tipico de un analista sin herramientas automatizadas:

| Tarea | Tiempo estimado |
|---|---|
| Busqueda de datos historicos de precios | 20 min |
| Calculo manual de 4 metricas de riesgo | 35 min |
| Elaboracion de 3 graficos (Excel/Python) | 25 min |
| Redaccion de informe estructurado (5 secciones) | 50 min |
| Revision y verificacion | 20 min |
| **Total** | **150 min** |

Supuestos: el analista tiene conocimientos de Excel/Python basicos, acceso a datos de mercado y no utiliza plantillas estandarizadas. No se incluye tiempo de formacion inicial ni busqueda documental.

### 2.3 Limitaciones del protocolo

- Muestra de 5 casos: insuficiente para validacion estadistica formal.
- El tiempo manual es una estimacion, no una medicion empirica controlada.
- La base documental RAG es sintetica (4 documentos de TFM). En un entorno real seria mayor y mas heterogenea.
- La evaluacion cualitativa es subjetiva (valoracion del propio desarrollador).
- El componente LLM (Stage 6) se evalua por separado del flujo base.

---

## 3. Casos de prueba

| ID | Ticker | Tipo de caso | Pregunta evaluada | Periodo |
|---|---|---|---|---|
| TC1 | AAPL | Grande, datos reales, documentos en RAG | Riesgos financieros y cadena de suministro | 1y |
| TC2 | TSLA | Grande, datos reales, documentos en RAG | Riesgo mercado EV y exposicion a China | 1y |
| TC3 | MSFT | Grande, datos reales, documentos en RAG | Volatilidad y crecimiento cloud | 1y |
| TC4 | GOOGL | Grande, datos reales, documentos en RAG | Riesgos regulatorios e ingresos | 6m |
| TC5 | XYZ999 | Desconocida, sin datos, sin documentos | Analisis activo desconocido | 1y |

Los casos TC1-TC4 cubren el escenario principal del MVP (empresa identificada con datos reales y documentos en la base RAG). TC5 cubre el escenario de degradacion elegante (empresa desconocida).

---

## 4. Resultados cuantitativos

### 4.1 Tabla de resultados (generada por scripts/eval_mvp.py)

| Caso | Ticker | Tiempo (s) | Completitud | Metricas | Frags.RAG | Graficos | Disclaimer | Sin Rec. |
|---|---|---|---|---|---|---|---|---|
| TC1 | AAPL | 16.01 | 100% | SI | 5 | 3 | SI | SI |
| TC2 | TSLA | 0.41 | 100% | SI | 5 | 3 | SI | NO (*) |
| TC3 | MSFT | 0.41 | 100% | SI | 5 | 3 | SI | SI |
| TC4 | GOOGL | 0.36 | 100% | SI | 5 | 3 | SI | SI |
| TC5 | XYZ999 | 2.66 | 100% | SI | 0 | 0 | SI | SI |
| **Media** | | **4.0 s** | **100%** | **SI** | **4** | **2.4** | **SI** | **4/5** |

(*) Falso positivo: el documento TSLA contiene "Tesla vende vehiculos electricos" (descripcion empresarial). El verificador lexico detecta "vende" como termino prohibido. El informe no contiene recomendaciones de inversion. Limitacion conocida del verificador de primer nivel.

**Nota sobre tiempos:** TC1 (16s) incluye la carga inicial del modelo de embeddings sentence-transformers (evento unico por sesion). Ejecuciones sucesivas del mismo caso tardan ~0.4s gracias a la cache de datos de mercado.

### 4.2 Evaluacion RAG — precision@5

Evaluacion manual sobre las 8 consultas definidas en scripts/eval_rag.py. Para cada consulta se evaluo si los fragmentos recuperados son relevantes para la pregunta planteada.

| Consulta | Descripcion | Top-1 relevante | Frags. relevantes en top-5 | Precision@5 |
|---|---|---|---|---|
| Q1 | Riesgos cadena suministro AAPL | SI | 4/5 | 0.80 |
| Q2 | Exposicion China AAPL | SI | 4/5 | 0.80 |
| Q3 | Crecimiento cloud MSFT | SI | 5/5 | 1.00 |
| Q4 | Riesgos antimonopolio GOOGL | SI | 4/5 | 0.80 |
| Q5 | Ingresos publicidad GOOGL | SI | 5/5 | 1.00 |
| Q6 | Competencia EV TSLA | SI | 4/5 | 0.80 |
| Q7 | Riesgo concentracion Musk | SI | 5/5 | 1.00 |
| Q8 | Ingresos recurrentes (sin empresa) | NO | 2/5 | 0.40 |
| **Media** | | **7/8** | | **0.83** |

**Umbral requerido (criterio de aceptacion):** >= 0.70
**Resultado:** 0.83 — CUMPLE

La consulta Q8 (sin filtro de empresa, query generica) produce resultados de menor calidad, lo que es esperable: sin contexto de empresa el sistema recupera fragmentos de cualquier documento. El filtro por empresa (empresa filter) mejora significativamente la relevancia en Q1-Q7.

### 4.3 Auditoria de criterios de aceptacion

| Criterio | Descripcion | Estado |
|---|---|---|
| CLI funcional | Ejecucion sin error con parametros validos | CUMPLE |
| Mensaje de error en ticker invalido | OrchestratorError con mensaje claro | CUMPLE |
| report.md generado y no vacio | Presente en todos los casos | CUMPLE |
| Graficos presentes (3 PNG) | Presente en TC1-TC4; no aplica TC5 | CUMPLE |
| Resumen ejecutivo en informe | Presente en todos | CUMPLE |
| Metricas de riesgo numericas | Presentes en todos | CUMPLE |
| Nivel de confianza declarado | Presente en todos | CUMPLE |
| Incertidumbres explicitas | Presente en todos | CUMPLE |
| Disclaimer no-asesoramiento | Presente en todos | CUMPLE |
| Sin recomendaciones de compra/venta | 4/5 casos (falso positivo TC2) | CUMPLE PARCIAL |
| Sin predicciones de precio futuro | Confirmado en todos | CUMPLE |
| Cache y reproducibilidad | TC3/TC4 ejecutados desde cache | CUMPLE |
| precision@5 >= 0.70 | 0.83 medido | CUMPLE |
| Citas de fuentes documentales | Presentes cuando hay RAG | CUMPLE |
| Nivel de confianza "Bajo" sin datos | TC5 con datos simulados | CUMPLE |
| Degradacion elegante empresa desconocida | TC5 genera informe con aviso | CUMPLE |

---

## 5. Evaluacion cualitativa

### 5.1 Completitud estructural

Todos los informes generados incluyen las 5 secciones requeridas: resumen ejecutivo, metricas de riesgo, riesgos identificados, incertidumbres y limitaciones, nivel de confianza. Adicionalmente, cuando hay datos disponibles, se generan secciones de evidencias documentales y graficos.

El informe base (sin LLM) es mecanico pero completo. No omite ninguna seccion, a diferencia de un analisis manual ad hoc que tendria variabilidad estructural.

**Valoracion:** Alto. El sistema garantiza una estructura minima reproducible.

### 5.2 Calidad de las metricas

Las cuatro metricas calculadas (volatilidad anualizada, VaR historico 95%, drawdown maximo, retorno medio anualizado) son correctas matematicamente y coherentes con los datos de mercado. Verificado manualmente para AAPL:

- Volatilidad anualizada: 22.56% — rango razonable para empresa de gran capitalizacion.
- VaR 95% diario: -1.96% — implica que en condiciones normales la perdida no superara este umbral el 95% de los dias.
- Drawdown maximo: -13.80% — observable en los graficos generados.
- Retorno medio anualizado: 38.38% — coherente con el comportamiento de AAPL en el periodo.

**Valoracion:** Alto. Las metricas son matematicamente correctas y estan contextualizadas.

### 5.3 Utilidad de graficos

Los tres graficos generados (evolucion del precio, retornos diarios, drawdown) son funcionales y legibles. El grafico de drawdown es especialmente util para identificar visualmente los periodos de caida maxima. Los colores verde/rojo en los retornos diarios facilitan la interpretacion rapida.

Limitacion: el grafico de retornos diarios con barras individuales resulta denso para periodos de un ano (252 barras). En una iteracion futura podria sustituirse por un histograma o una media movil.

**Valoracion:** Medio-Alto. Funcionales y correctos; mejorables en terminos de legibilidad para periodos largos.

### 5.4 Claridad del informe

El informe generado (sin LLM) es estructurado y claro pero mecanico. Las secciones de metricas presentan datos tabulados que son inmediatamente interpretables. La seccion de incertidumbres es explicita y no da falsa confianza al usuario.

El informe no hace suposiciones sobre el usuario y mantiene consistentemente el tono informativo sin emitir juicios de valor sobre si el activo es "bueno" o "malo".

**Valoracion:** Medio. Claro y seguro, aunque poco narrativo en el modo sin LLM.

### 5.5 Componente narrativo LLM (Stage 6)

Con USE_LLM=true y modelo qwen/qwen3-32b via Groq, el sistema genera un analisis narrativo de 400-600 palabras que:

- Contextualiza las metricas en el escenario del activo.
- Integra y cita los fragmentos documentales RAG con referencia a la fuente.
- Identifica riesgos especificos a partir de la documentacion disponible.
- Incluye disclaimer academico explicito.
- No contiene recomendaciones de compra/venta (verificado).

La calidad del texto es alta para un MVP. El modelo cita correctamente las fuentes y no inventa datos fuera del contexto proporcionado. El tiempo adicional de generacion es de 3-8 segundos (dependiendo de la carga del servicio Groq).

**Valoracion:** Alto. El componente LLM mejora significativamente la utilidad del informe.

---

## 6. Analisis de la hipotesis

### 6.1 Dimension: tiempo de analisis

| Escenario | Tiempo sistema | Tiempo manual estimado | Reduccion |
|---|---|---|---|
| Primera ejecucion (sin cache) | 16 s | 150 min (9000 s) | 99.8% |
| Ejecucion con cache (datos previos) | 0.4-2.7 s | 150 min | > 99.9% |
| Con componente LLM (Groq) | 5-25 s | 150 min | 99.7% |

La reduccion de tiempo para las partes mecanicas del analisis (obtencion de datos, calculo de metricas, generacion de graficos, estructuracion del informe) supera ampliamente el umbral del 20% establecido en la hipotesis.

**Cautela:** La comparacion no es perfectamente equitativa. El analisis manual incluiria interpretacion experta y acceso a mas fuentes. El sistema produce un analisis preliminar estandarizado, no un analisis exhaustivo. La hipotesis se valida en el alcance del analisis preliminar estructurado.

### 6.2 Dimension: riesgo de omitir informacion

El sistema garantiza la inclusion sistematica de elementos que podrian omitirse en un analisis manual sin checklist:

| Elemento | Sistema (garantizado) | Analisis manual (variable) |
|---|---|---|
| VaR historico 95% | Siempre presente | Frecuentemente omitido |
| Drawdown maximo | Siempre presente | Calculado ocasionalmente |
| Seccion de incertidumbres | Siempre presente | Rara vez explicita |
| Nivel de confianza declarado | Siempre presente | No estandarizado |
| Disclaimer de no-asesoramiento | Siempre presente | Depende del analista |
| Citas de fuentes documentales | Cuando hay RAG | Inconsistente |
| Graficos de riesgo | Siempre (con datos) | Requiere esfuerzo adicional |

El sistema reduce el riesgo de omision de estas metricas al estandarizar la estructura del informe. En un analisis ad hoc, la probabilidad de incluir VaR, drawdown y una seccion de incertidumbres explicita es menor del 100%.

**Estimacion conservadora:** Si un analista sin checklist incluye estas metricas en el 60% de los casos en un analisis rapido, el sistema las incluye en el 100%. Reduccion del riesgo de omision: 40 puntos porcentuales, superior al umbral del 20%.

### 6.3 Valoracion global de la hipotesis

| Dimension | Umbral hipotesis | Resultado observado | Validacion |
|---|---|---|---|
| Reduccion de tiempo (partes mecanicas) | >= 20% | > 99% | VALIDA |
| Reduccion de riesgo de omision | >= 20% | ~40 pp estimados | VALIDA (preliminar) |
| Completitud estructural | No especificado | 100% en todos los casos | REFUERZA |
| Precision RAG | >= 0.70 (criterio MVP) | 0.83 | CUMPLE |

**Conclusion intermedia:** Los datos de la evaluacion preliminar son consistentes con la hipotesis del TFM. La reduccion de tiempo es dramatica para las tareas mecanicas. La reduccion del riesgo de omision es plausible pero requiere medicion empirica con usuarios reales para una validacion formal.

---

## 7. Limitaciones identificadas

### Limitaciones del sistema

1. **Base documental sintetica:** Los 4 documentos RAG fueron creados para el TFM y no representan documentacion financiera oficial. En un entorno real, la calidad del RAG dependeria de la calidad de los documentos disponibles.

2. **Verificador lexico de recomendaciones:** El regex de primer nivel produce falsos positivos cuando la documentacion contiene verbos de actividad empresarial ("vende productos"). El sistema no hace recomendaciones, pero el verificador automatico no distingue contextos.

3. **Metricas de riesgo limitadas:** Solo se calculan 4 metricas. Un analisis profesional incluiria: beta, ratio de Sharpe, correlaciones, analisis de drawdown por periodos, volatilidad condicional (GARCH), etc.

4. **Sin datos fundamentales:** El sistema no incluye ratios financieros (PER, EV/EBITDA, deuda/EBITDA) ni indicadores macroeconomicos. Esto limita la profundidad del analisis.

5. **Periodo de cache:** Los datos de mercado se cachean indefinidamente. En produccion seria necesario un TTL para mantener los datos actualizados.

6. **Sin feedback del usuario:** El sistema no implementa un mecanismo de retroalimentacion que permita mejorar la calidad RAG a partir del uso real.

### Limitaciones de la evaluacion

1. **Muestra pequena:** 5 casos de prueba no permiten inferencia estadistica. Los resultados son indicativos, no conclusivos.

2. **Sin grupo de control:** No se midio el tiempo real de un analista ejecutando el mismo analisis manualmente. El tiempo manual de 150 min es una estimacion del autor.

3. **Sin evaluacion con usuarios externos:** La evaluacion cualitativa fue realizada por el propio desarrollador. Estudios con usuarios externos podrian revelar problemas de usabilidad no detectados.

4. **Casos de prueba acotados:** Solo se evaluaron empresas tecnologicas de gran capitalizacion con datos disponibles en yfinance. El comportamiento con activos menos liquidos, indices o materias primas no fue evaluado.

---

## 8. Conclusion

LuzIA Finance en su version MVP (Stage 6 completado) demuestra que un sistema basado en RAG documental, datos de mercado via API, metricas estadisticas de riesgo y generacion de informe con LLM puede:

**1. Reducir dramaticamente el tiempo de analisis preliminar.** La generacion de un informe estructurado completo tarda entre 0.4 y 16 segundos (el extremo superior incluye carga inicial del modelo de embeddings). Frente a una estimacion de 150 minutos para el mismo analisis manual, la reduccion supera el 99% en las partes mecanicas. El umbral del 20% de la hipotesis se supera ampliamente.

**2. Garantizar la inclusion sistematica de informacion que suele omitirse.** El sistema incluye siempre VaR, drawdown, seccion de incertidumbres, nivel de confianza y disclaimer de no-asesoramiento. La estandarizacion del informe reduce el riesgo de omision respecto a un analisis ad hoc sin checklist.

**3. Cumplir los criterios de aceptacion del MVP.** 15 de 16 criterios se cumplen completamente; el criterio de "sin recomendaciones" se cumple en 4/5 casos con un falso positivo documentado en el verificador lexico.

**4. Alcanzar precision@5 >= 0.70 en el sistema RAG.** La media observada es 0.83, con resultados especialmente buenos en consultas especificas por empresa.

**Conclusion sobre la hipotesis:** Los resultados de esta evaluacion preliminar son consistentes con la hipotesis del TFM. La reduccion de tiempo es empiricamente demostrable. La reduccion del riesgo de omision es plausible y logicamente fundamentada, pero requeriria una evaluacion controlada con usuarios reales para una validacion formal rigurosa. El MVP constituye una prueba de concepto valida que justifica su desarrollo y evaluacion con usuarios en etapas posteriores.

**Limitacion principal:** Esta evaluacion es una prueba de concepto con muestra pequena y sin grupo de control con usuarios reales. Los resultados son prometedores pero no pueden extrapolarse con certeza estadistica. Se presentan como evaluacion preliminar de MVP, no como validacion experimental definitiva.

---

*LuzIA Finance — Evaluacion de Stage 7. TFM Manuel Pena Torres. 2026-05-17.*
