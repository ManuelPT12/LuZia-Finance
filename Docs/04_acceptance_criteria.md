# LuzIA Finance — Criterios de Aceptacion del MVP

## Criterio 1: CLI funcional

- [ ] `luzia-analyze --ticker AAPL --question "..." --period 1y` ejecuta sin error.
- [ ] El comando muestra la ruta del directorio de outputs al terminar.
- [ ] El comando falla con mensaje claro si el ticker es invalido.
- [ ] El comando falla con mensaje claro si el periodo no es soportado.
- [ ] Si la empresa no se identifica, el sistema pide descripcion al usuario y sugiere alternativas.

## Criterio 2: Outputs generados

Para cualquier run completado, el directorio `outputs/reports/<run_id>/` debe contener:

- [ ] `report.md` no vacio.
- [ ] `charts/price.png` existente y no corrupto.
- [ ] `charts/return_hist.png` con VaR marcado visualmente.
- [ ] `charts/drawdown.png` existente y no corrupto.

## Criterio 3: Contenido del informe

- [ ] El informe incluye resumen ejecutivo.
- [ ] El informe cita al menos un fragmento documental con su fuente.
- [ ] El informe incluye las metricas de riesgo numericas.
- [ ] El informe declara el nivel de confianza (Alto / Medio / Bajo).
- [ ] El informe declara al menos una incertidumbre explicita.
- [ ] El informe declara las limitaciones del analisis.
- [ ] El informe NO contiene recomendaciones de compra o venta.
- [ ] El informe NO contiene predicciones de precio futuro.

## Criterio 4: Metricas de riesgo correctas

- [ ] `volatilidad_anualizada` es un float positivo razonable (0.1 - 0.6 aprox.).
- [ ] `var_95_hist` es un float negativo (perdida esperada).
- [ ] `var_95_param` es un float negativo.
- [ ] `max_drawdown` es un float negativo (entre -1 y 0).

## Criterio 5: Sistema RAG

- [ ] El vectorstore se construye sin error a partir de los documentos en `/data/raw/`.
- [ ] `retrieve(query, k=5)` devuelve resultados con fuente y score de similitud.
- [ ] **precision@5 >= 0.7** en las 8 consultas de validacion.
- [ ] El informe cita la fuente exacta del fragmento recuperado.

## Criterio 6: Cache y reproducibilidad

- [ ] Un segundo run con los mismos parametros no hace llamadas a yfinance (usa cache).
- [ ] Un segundo run con los mismos parametros produce las mismas metricas numericas.
- [ ] Todos los datos tienen version explicita y son reproducibles.

## Criterio 7: Verificacion de coherencia

- [ ] El modulo de verificacion detecta al menos una afirmacion sin evidencia documental en una prueba sintetica.
- [ ] El nivel de confianza baja a "Bajo" cuando los datos disponibles son insuficientes.
- [ ] El informe incluye seccion de advertencias si la verificacion detecta problemas.

## Criterio 8: Pruebas funcionales con 3 casos de uso

- [ ] **Caso 1 (empresa grande):** informe completo generado con metricas, graficos y citas documentales.
- [ ] **Caso 2 (empresa mediana):** informe generado con advertencia de datos parciales si procede.
- [ ] **Caso 3 (empresa desconocida):** el sistema explica que no tiene datos y sugiere alternativas similares.
- [ ] Log de pruebas documentado con errores encontrados y su resolucion.

## Criterio 9: Feedback del usuario

- [ ] Al finalizar el analisis, el sistema pregunta por la utilidad del informe (1-5).
- [ ] La valoracion y comentario se persisten correctamente en `logs/feedback.jsonl`.

## Criterio 10: Calidad de codigo

- [ ] `ruff check .` pasa sin errores.
- [ ] `ruff format .` no produce cambios.
- [ ] No hay prints en el codigo (solo logging).
- [ ] No hay rutas hardcodeadas fuera del fichero de configuracion.
- [ ] `pytest` pasa sin errores.

## Criterio de aceptacion global

El MVP se considera aceptado cuando:
1. Los criterios 1-4 pasan completamente.
2. El criterio 5 (RAG) alcanza precision@5 >= 0.7.
3. Al menos el caso de uso 1 del criterio 8 es completamente funcional.
4. El criterio 10 (calidad) pasa.

Los criterios 6, 7, 9 y los casos 2 y 3 del criterio 8 son deseables pero pueden documentarse como trabajo futuro si no se completan en el plazo del TFM.
