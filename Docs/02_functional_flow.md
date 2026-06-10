# LuzIA Finance — Flujo Funcional

## Diagrama de flujo

```
Usuario
  |
  v
[CLI] ticker + pregunta + horizonte temporal
  |
  v
[1. Recibir consulta del usuario]
  |
  v
[2. Validar entrada]
  - ticker valido, pregunta coherente
  - si no valida --> mensaje de error claro y fin
  |
  v
[3. Identificar y clasificar el activo]
  - Empresa con datos suficientes       --> continua
  - Empresa con informacion limitada    --> continua con advertencia
  - Empresa no identificada             --> paso 4
  |
  v
[4. Solicitar contexto adicional] (solo si empresa no identificada)
  - El sistema pide descripcion de actividad al usuario
  - Explica de que tipo de empresa se trata
  - Sugiere empresas similares con datos disponibles
  |
  v
[5. Recuperacion documental (RAG)]
  - Carga vectorstore local (FAISS / ChromaDB)
  - retrieve(query, k=5) --> top-k chunks con fuente y score de similitud
  - Si no hay vectorstore --> continua con limitacion anotada
  |
  v
[6. Obtencion de datos de mercado]
  - get_prices(ticker, periodo) --> cache primero, API si no hay cache
  - Guardar en cache local para reproducibilidad
  - yfinance primaria / Alpha Vantage fallback
  |
  v
[7. Analisis estadistico y generacion de graficos]
  - compute_volatility(prices) --> volatilidad historica anualizada (sqrt(252))
  - compute_var(prices, conf=0.95) --> VaR historico y parametrico
  - compute_drawdown(prices) --> max drawdown pico a valle
  - Graficos: price.png, return_hist.png con VaR marcado, drawdown.png
  |
  v
[8. Generacion del informe]
  - generate_report(chunks_RAG, metricas, graficos, pregunta) --> LLM
  - Informe estructurado: resumen, contexto citado, metricas, riesgos, incertidumbres, nivel de confianza
  |
  v
[9. Verificacion de coherencia]
  - Detecta afirmaciones sin respaldo documental
  - Ajusta nivel de confianza (Alto / Medio / Bajo)
  - Senala limitaciones e incertidumbres explicitamente
  - Si datos muy limitados --> informe con advertencias, no se bloquea
  |
  v
[10. Entrega del resultado]
  - Exportar report.md (y report.pdf si posible)
  - Guardar graficos en outputs/charts/
  - Mostrar ruta de salida al usuario
  |
  v
[11. Recogida de feedback] (opcional)
  - Valoracion 1-5 + comentario libre
  - Persistir en logs/feedback.jsonl
```

## Descripcion de cada etapa

### 1. Recibir consulta
El usuario ejecuta el comando CLI con ticker, pregunta y horizonte temporal. El sistema construye el estado inicial del agente.

### 2. Validar entrada
Comprueba que el ticker no este vacio, el periodo sea valido y la pregunta sea coherente con el scope del MVP (no trading, no prediccion de precio).

### 3. Identificar y clasificar el activo
El sistema intenta identificar la empresa o activo en sus fuentes disponibles y clasifica:
- **Datos suficientes**: continua el flujo normal.
- **Informacion limitada**: continua pero el informe incluye advertencia de datos escasos.
- **No identificada**: va al paso 4.

### 4. Solicitar contexto adicional
Solo si la empresa no puede identificarse. El sistema pide al usuario una breve descripcion de la actividad. A partir de esa descripcion, explica de que tipo de empresa se trata y sugiere empresas similares mas conocidas con datos disponibles.

### 5. Recuperacion documental (RAG)
`retrieve(query, k=5)` devuelve los top-5 chunks mas relevantes del vectorstore con su fuente y score de similitud. Si no hay vectorstore construido, el flujo continua anotando la limitacion.

### 6. Obtencion de datos de mercado
`get_prices(ticker, periodo)` consulta cache local primero. Si no hay cache valida, llama a yfinance (Alpha Vantage como fallback). Guarda la respuesta en cache con clave ticker+fecha para garantizar reproducibilidad.

### 7. Analisis estadistico y graficos
- `compute_volatility`: desviacion estandar de retornos diarios anualizados (sqrt(252)). Si la serie es corta, reduce la ventana e indica en el informe que la metrica es orientativa.
- `compute_var`: VaR historico al 95% (prioritario) y parametrico normal. Se senala en el informe la limitacion del modelo parametrico si los retornos no son normales.
- `compute_drawdown`: caida maxima desde maximo historico (pico a valle).
- Graficos: evolucion de precios, distribucion de retornos con VaR marcado, drawdown.

### 8. Generacion del informe
El LLM recibe los chunks RAG, las metricas calculadas, los paths de graficos y la pregunta del usuario. Genera un informe estructurado citando solo fragmentos recuperados (no inventa datos). El prompt restringe explicitamente las alucinaciones.

### 9. Verificacion de coherencia
Paso post-generacion que detecta afirmaciones sin evidencia documental. Usa heuristicas simples (la afirmacion aparece en algun chunk recuperado?) antes de usar un segundo LLM como juez. Ajusta el nivel de confianza del informe.

### 10. Entrega del resultado
Exporta `report.md` y `report.pdf` (si la conversion funciona; si no, solo Markdown como formato principal del MVP). Guarda todos los outputs con timestamp en la carpeta de outputs.

### 11. Recogida de feedback
Opcional. El sistema pregunta al usuario si el informe ha sido util (1-5 + comentario). Persiste en `logs/feedback.jsonl` para iteraciones futuras.

## Componentes tecnicos por etapa

| Etapa | Componente |
|---|---|
| CLI y validacion | argparse / Typer + modulo de seguridad |
| Orquestacion | Python (main.py) + LangGraph |
| RAG | FAISS / ChromaDB + modelo de embeddings |
| Datos de mercado | yfinance / Alpha Vantage + cache local |
| Metricas y graficos | pandas + matplotlib |
| Generacion de informe | LangChain + LLM (OpenAI / Ollama) |
| Verificacion | LangChain + heuristicas propias |
| Almacenamiento | Sistema de ficheros local estructurado |

## Datos necesarios y dificultad de obtencion

| Etapa | Datos | Dificultad |
|---|---|---|
| Entrada usuario | Ticker, pregunta, horizonte | Baja (los da el usuario) |
| RAG | Informes, comunicados, noticias | Media (recopilacion previa necesaria) |
| Datos de mercado | Precios, ratios, macro | Media (APIs publicas, requieren configuracion) |
| Metricas | Calculadas por el sistema | Baja (automatico) |
| Graficos | Generados por el sistema | Baja (automatico) |
