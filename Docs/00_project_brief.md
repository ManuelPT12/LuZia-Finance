# LuzIA Finance — Project Brief

## Problema que resuelve

En el campo economico, los analistas y quienes toman decisiones tienen que examinar empresas, inversiones o posibles asociaciones utilizando informacion muy variada: reportes financieros, resultados trimestrales, noticias y cifras del mercado. Este trabajo se hace manualmente, consume mucho tiempo y puede provocar sesgos, errores u omisiones de datos importantes.

Muchas decisiones se fundamentan en analisis que carecen de estructura o en metricas aisladas, sin una vision global que una contexto, datos concretos y evaluacion de riesgos, lo que incrementa la incertidumbre y las posibilidades de decisiones incorrectas.

## Solucion propuesta

Un sistema de IA que apoye las decisiones financieras combinando informacion documental y datos numericos en una sola plataforma, generando informes claros y organizados.

La meta no es reemplazar al analista, sino ayudarle a estructurar la informacion, detectar riesgos y disminuir la carga mental del analisis.

## Hipotesis a validar

> Si construyo un agente de IA que combine documentacion financiera no estructurada (informes y noticias) mediante RAG, datos financieros estructurados obtenidos a traves de APIs y metricas estadisticas basicas de riesgo, y presento los resultados en un informe claro y verificable, el analista podra tomar decisiones mejor fundamentadas, reduciendo el tiempo de analisis y el riesgo de omitir informacion relevante en al menos un 20%.

La hipotesis se basa en que, al disponer de informacion organizada, contextualizada y acompanada de metricas objetivas, el usuario mejora su capacidad de analisis sin necesidad de conocimientos avanzados en estadistica o programacion.

## Como validar la hipotesis

- Ejecutar el MVP en distintos casos de uso simulados comparando con analisis manual.
- Verificar si el informe es mas estructurado y completo que un analisis tradicional.
- Verificar si el sistema identifica riesgos que podrian pasar desapercibidos sin apoyo automatizado.
- Verificar si las metricas y graficos ayudan a interpretar mejor el nivel de riesgo.
- Medir si el tiempo para obtener un analisis preliminar se reduce significativamente.
- Recoger percepcion del usuario sobre claridad, utilidad y confianza mediante evaluacion cualitativa.

Si se observa mejora clara en la calidad del analisis, reduccion del tiempo empleado y mayor sensacion de control por parte del usuario, la hipotesis queda validada.

## Descripcion del sistema

LuzIA Finance es un agente local de soporte a la decision financiera que combina:

- Recuperacion documental mediante RAG.
- Datos financieros estructurados mediante APIs.
- Metricas estadisticas basicas de riesgo.
- Graficos explicativos.
- Informe final estructurado, verificable y prudente.

El sistema **no** hace prediccion de precios, recomendaciones automaticas de inversion ni toma decisiones autonomas. Toda decision queda siempre bajo criterio humano.

## Stack tecnologico

| Capa | Tecnologia |
|---|---|
| Lenguaje | Python 3.11+ |
| Orquestacion | LangGraph |
| Chains LLM | LangChain |
| Embeddings | text-embedding-3-small / sentence-transformers |
| Vector store | FAISS / ChromaDB |
| Datos de precio | yfinance (primaria) / Alpha Vantage (fallback) |
| Documentos | SEC EDGAR, CNMV, Reuters RSS |
| Datos tabulares | pandas |
| Visualizacion | matplotlib |
| CLI | argparse / Typer |
| Calidad | ruff, pytest |

## Audiencia

TFM academico. Evaluadores: tutor y tribunal. Uso demostrativo, no produccion.

## Restricciones clave

- CLI primero, sin interfaz web en el MVP.
- Sin login, usuarios ni dashboards.
- Sin prediccion de precios ni senales de compra/venta.
- Todos los datos deben poder cachearse o versionarse.
- No avanzar de stage sin prueba minima pasando.
