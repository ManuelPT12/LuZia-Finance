# LuzIA Finance — Roadmap MVP

Fuente: `Docs_Originales/Luzia_Finance_Roadmap_MVP.xlsx`

## Resumen por semanas

| Semana | Bloque | Hito |
|---|---|---|
| 1 | Infraestructura y setup + inicio de datos | — |
| 2 | Datos completos + Sistema RAG + inicio metricas | Dataset listo / RAG funcional |
| 3 | Metricas completas + graficos + generacion de informe | Metricas implementadas |
| 4 | Interfaz CLI + integracion end-to-end + testing | MVP funcional / Primer test con usuario |

---

## Bloque 1 — Infraestructura y setup (Semana 1)

### Tarea 1.1 — Definir estructura del proyecto
Crear estructura de carpetas, repositorio Git, entorno virtual Python y fichero de configuracion base (config.yaml).
- **Duracion:** 1 dia
- **Dependencias:** ninguna
- **Riesgo:** ninguno relevante

### Tarea 1.2 — Configurar dependencias y librerias
Instalar y verificar: LangChain, FAISS/ChromaDB, pandas, matplotlib, requests, python-dotenv y cliente LLM (OpenAI / Ollama).
- **Duracion:** 1 dia
- **Dependencias:** 1.1
- **Riesgo:** incompatibilidad de versiones. **Plan B:** fijar versiones exactas en requirements.txt desde el inicio; usar entorno Docker si persiste el conflicto.

### Tarea 1.3 — Configurar logging, cache y almacenamiento local
Implementar sistema de logs estructurados y carpetas para cache de API, graficos, resultados e informes.
- **Duracion:** 1 dia
- **Dependencias:** 1.2
- **Riesgo:** ninguno relevante

### Tarea 1.4 — Disenar flujo de orquestacion principal
Codificar el esqueleto del agente: entrada -> validacion -> RAG -> APIs -> metricas -> informe. Output: modulo main.py ejecutable con stubs.
- **Duracion:** 2 dias
- **Dependencias:** 1.3
- **Riesgo:** el flujo no encaja con los modulos reales al integrarlos. **Plan B:** usar interfaces bien definidas (funciones con firma fija) desde el principio para desacoplar modulos.

---

## Bloque 2 — Datos (Semanas 1-2)

### Tarea 2.1 — Recopilar documentos financieros
Descargar informes anuales (PDF), comunicados y noticias de 4-5 empresas de referencia. Output: >= 15 documentos en `/data/raw/`.
- **Duracion:** 3 dias
- **Dependencias:** 1.1
- **Riesgo:** documentos con restricciones de acceso o formato no procesable. **Plan B:** usar SEC EDGAR, CNMV, Reuters RSS o reducir corpus a 3 empresas bien documentadas.

### Tarea 2.2 — Preprocesar y limpiar documentos
Convertir PDFs a texto plano, eliminar ruido (cabeceras, pies de pagina) y segmentar en chunks de 500 tokens con solapamiento de 50.
- **Duracion:** 2 dias
- **Dependencias:** 2.1
- **Riesgo:** PDFs escaneados no extraen texto. **Plan B:** aplicar OCR (pytesseract) o descartar documentos que no superen umbral minimo de calidad.

### Tarea 2.3 — Estructurar y versionar el dataset — HITO: Dataset listo
Anadir metadatos a cada chunk (empresa, fecha, tipo de documento) y guardar en JSON con version explicita. Output: dataset v1.0 en `/data/processed/`.
- **Duracion:** 1 dia
- **Dependencias:** 2.2
- **Riesgo:** metadatos incompletos. **Plan B:** esquema minimo obligatorio (empresa + fecha), campos opcionales marcados como 'desconocido'.

---

## Bloque 3 — Sistema RAG (Semana 2)

### Tarea 3.1 — Generar embeddings de documentos
Aplicar modelo de embeddings (text-embedding-3-small o sentence-transformers/all-MiniLM-L6-v2) a todos los chunks. Output: vectores en `/data/embeddings/`.
- **Duracion:** 2 dias
- **Dependencias:** 2.3
- **Riesgo:** coste elevado de API o limite de rate. **Plan B:** modelo local gratuito (sentence-transformers) sin coste ni limites.

### Tarea 3.2 — Construir y persistir base vectorial local
Indexar embeddings en FAISS o ChromaDB y persistir en disco. Output: indice cargable sin regenerar embeddings.
- **Duracion:** 1 dia
- **Dependencias:** 3.1
- **Riesgo:** ninguno relevante

### Tarea 3.3 — Implementar pipeline de recuperacion (retriever)
Codificar `retrieve(query, k=5)` que devuelve top-k chunks con fuente y score de similitud. Output: funcion integrable en el flujo principal.
- **Duracion:** 2 dias
- **Dependencias:** 3.2
- **Riesgo:** recuperacion poco precisa. **Plan B:** ajustar tamano de chunk y solapamiento, o anadir filtro por metadatos (empresa) antes de la busqueda semantica.

### Tarea 3.4 — Validar calidad del retriever — HITO: RAG funcional
Ejecutar 8 consultas representativas y verificar manualmente relevancia. Output: informe de calidad con **precision@5 >= 0.7**.
- **Duracion:** 2 dias
- **Dependencias:** 3.3
- **Riesgo:** precision@5 por debajo del umbral. **Plan B:** reducir k a 3, aplicar re-ranking por score minimo o incorporar busqueda hibrida (semantica + palabra clave).

---

## Bloque 4 — Datos de mercado y analisis (Semanas 2-3)

### Tarea 4.1 — Integrar API de precios historicos
Conectar con yfinance para descargar series OHLCV. Output: `get_prices(ticker, periodo)` con manejo de errores.
- **Duracion:** 2 dias
- **Dependencias:** 1.2
- **Riesgo:** API no disponible o ticker no reconocido. **Plan B:** yfinance primaria, Alpha Vantage fallback; notificar al usuario si no hay cobertura.

### Tarea 4.2 — Implementar cache local de datos de mercado
Guardar respuestas de API en `/data/cache/` con clave ticker+fecha para evitar llamadas repetidas y garantizar reproducibilidad.
- **Duracion:** 1 dia
- **Dependencias:** 4.1
- **Riesgo:** ninguno relevante

### Tarea 4.3 — Calcular volatilidad historica
`compute_volatility(prices)` -> desviacion estandar de retornos diarios anualizados (sqrt(252)), ventana de 252 dias.
- **Duracion:** 1 dia
- **Dependencias:** 4.2
- **Riesgo:** serie historica demasiado corta. **Plan B:** reducir ventana a datos disponibles e indicar en el informe que la metrica es orientativa.

### Tarea 4.4 — Calcular Value at Risk (VaR)
`compute_var(prices, conf=0.95)` -> VaR historico al 95% y parametrico (normal).
- **Duracion:** 1 dia
- **Dependencias:** 4.3
- **Riesgo:** distribucion no normal invalida el VaR parametrico. **Plan B:** priorizar VaR historico y senalar la limitacion del modelo parametrico en el informe.

### Tarea 4.5 — Calcular drawdown maximo
`compute_drawdown(prices)` -> max drawdown pico a valle.
- **Duracion:** 1 dia
- **Dependencias:** 4.3
- **Riesgo:** ninguno relevante

### Tarea 4.6 — Generar graficos explicativos — HITO: Metricas implementadas
Producir y guardar en `/outputs/charts/`: (1) evolucion de precios, (2) distribucion de retornos con VaR marcado, (3) drawdown. Output: 3 imagenes PNG por analisis.
- **Duracion:** 2 dias
- **Dependencias:** 4.4 y 4.5
- **Riesgo:** graficos poco legibles. **Plan B:** plantillas matplotlib predefinidas con parametros fijos.

---

## Bloque 5 — Generacion de informe (Semana 3)

### Tarea 5.1 — Disenar plantilla de informe estructurado
Definir estructura fija en Markdown: resumen ejecutivo, contexto documental (con citas), metricas cuantitativas, riesgos, incertidumbres y nivel de confianza.
- **Duracion:** 1 dia
- **Dependencias:** 3.4

### Tarea 5.2 — Implementar prompt de generacion de informe
Disenar y probar prompt que inyecta chunks RAG + metricas + pregunta del usuario. Output: `generate_report(context, metrics, query)` -> str.
- **Duracion:** 2 dias
- **Dependencias:** 5.1, 4.6, 4.2
- **Riesgo:** LLM genera contenido inventado (alucinaciones). **Plan B:** restringir el prompt a citar solo fragmentos recuperados e implementar verificacion de coherencia obligatoria.

### Tarea 5.3 — Implementar modulo de verificacion de coherencia
Paso post-generacion que detecta afirmaciones sin evidencia documental y ajusta nivel de confianza (Alto/Medio/Bajo). Output: informe revisado con seccion de advertencias.
- **Duracion:** 2 dias
- **Dependencias:** 5.2
- **Riesgo:** verificacion demasiado laxa o estricta. **Plan B:** heuristicas simples (la afirmacion aparece en algun chunk?) antes de usar un segundo LLM como juez.

### Tarea 5.4 — Exportar informe a Markdown y PDF
Exportacion automatica del informe final con graficos. Output: archivos `.md` y `.pdf` en `/outputs/reports/` por cada ejecucion.
- **Duracion:** 2 dias
- **Dependencias:** 5.3
- **Riesgo:** conversion a PDF con errores de formato. **Plan B:** entregar solo Markdown como formato principal del MVP y anadir PDF en iteracion posterior.

---

## Bloque 6 — Interfaz y testing (Semana 4)

### Tarea 6.1 — Implementar CLI con validacion de entrada
CLI (argparse o Typer) que recibe ticker, pregunta y horizonte, valida formato y gestiona empresa no identificada. Output: comando `luzia-analyze` ejecutable.
- **Duracion:** 2 dias
- **Dependencias:** 1.4
- **Riesgo:** ninguno relevante

### Tarea 6.2 — Integrar flujo completo end-to-end
Conectar todos los modulos (CLI -> RAG -> API -> metricas -> informe -> exportacion) en main.py. Output: flujo ejecutable de principio a fin sin errores bloqueantes.
- **Duracion:** 3 dias
- **Dependencias:** 5.4, 6.1, 4.6
- **Riesgo:** errores de integracion entre modulos. **Plan B:** priorizar el flujo minimo funcional (RAG + metricas + informe texto) antes de anadir exportacion y graficos.

### Tarea 6.3 — Ejecutar pruebas funcionales con 3 casos de uso — HITO: MVP funcional
Probar con 3 empresas distintas (grande, mediana, desconocida). Documentar errores y corregir los criticos. Output: log de pruebas y >= 3 informes generados.
- **Duracion:** 3 dias
- **Dependencias:** 6.2
- **Riesgo:** errores criticos que bloquean la demo. **Plan B:** preparar al menos 1 caso de uso completamente funcional y documentar los fallos de los otros como trabajo futuro.

### Tarea 6.4 — Implementar modulo de feedback opcional
Anadir al final del flujo CLI una valoracion (1-5 + comentario libre) y persistir en `/logs/feedback.jsonl`.
- **Duracion:** 1 dia
- **Dependencias:** 6.3
- **Riesgo:** ninguno relevante

### Tarea 6.5 — Sesion de test con usuario real — HITO: Primer test con usuario
Ejecutar el MVP con un usuario externo (analista o perfil similar), recoger feedback cualitativo estructurado y documentar hallazgos. Output: documento de observaciones.
- **Duracion:** 2 dias
- **Dependencias:** 6.4
- **Riesgo:** usuario no comprende la interfaz o el output no resulta util. **Plan B:** preparar caso de uso guiado (empresa + pregunta ya definidas) para controlar la experiencia.

---

## Hitos del proyecto

| Hito | Tarea | Semana |
|---|---|---|
| Dataset listo | 2.3 | 2 |
| RAG funcional (precision@5 >= 0.7) | 3.4 | 2 |
| Metricas implementadas | 4.6 | 3 |
| MVP funcional | 6.3 | 4 |
| Primer test con usuario | 6.5 | 4 |
