# LuzIA Finance

Agente local de soporte a la decision financiera. MVP de TFM universitario.

Combina recuperacion documental (RAG), datos de mercado via API y metricas estadisticas de riesgo para generar informes estructurados, verificables y auditables.

---

## Que hace

- Obtiene precios historicos via yfinance con cache local reproducible.
- Calcula metricas de riesgo: volatilidad anualizada, VaR historico al 95%, drawdown maximo, retorno medio anualizado.
- Genera tres graficos explicativos: evolucion del precio, retornos diarios y drawdown.
- Recupera fragmentos documentales relevantes mediante RAG local (ChromaDB + all-MiniLM-L6-v2).
- Genera un informe estructurado en Markdown.
- Ofrece un chatbot contextual basado en el informe activo (con Groq o fallback por palabras clave).
- Muestra noticias recientes del activo via yfinance con cache de 1 hora.
- Compara activos (base 100, drawdown, volatilidad movil) y ofrece un screener educativo por criterios historicos.
- Soporta materias primas (oro, plata, petroleo WTI/Brent, gas natural, cobre) como futuros continuos y ETFs proxy de estrategias indexadas (SPY, VOO, QQQ, VT, VTI, VEA, IEMG), siempre con instrumento, simbolo, tipo, categoria, fuente y limitaciones explicitas (aviso de futuro; ETF proxy != fondo indexado tradicional). No aplica SEC EDGAR a estos instrumentos.
- Recoge feedback local (Util / No util con motivos y comentario) en SQLite, sin DB externa.
- Tema visual verde financiero centralizado (paleta CSS unica).
- Guarda un historial de informes descargables.

## Que no hace

- No predice precios.
- No recomienda comprar, vender ni mantener activos.
- No da asesoramiento financiero de ningun tipo.
- No requiere login ni base de datos externa.
- No usa datos en tiempo real (usa cache para reproducibilidad).

---

## Arquitectura resumida

```
app.py                        <- Entrada Streamlit (st.navigation)
pages/
  analyze.py                  <- Analizar empresa
  assistant.py                <- Chatbot contextual
  news.py                     <- Noticias recientes
  history.py                  <- Historial de informes
  methodology.py              <- Metodologia y limitaciones

src/luzia_finance/
  config.py                   <- Rutas y variables centralizadas
  main.py                     <- CLI Typer (luzia-analyze)
  core/
    orchestrator.py           <- Flujo principal (run_analysis)
    analysis_result.py        <- Dataclass AnalysisResult
    report.py                 <- Constructor del informe Markdown
    resolver.py               <- Resolucion de ticker a AssetInfo
    validator.py              <- Validacion de entrada
  market_data/
    fetcher.py                <- get_prices() + yfinance
    cache.py                  <- Cache JSON local de precios
    schema.py                 <- PriceRecord, PriceSeries
  analytics/
    risk_metrics.py           <- Funciones puras de riesgo
    metrics.py                <- RiskMetrics + calculo/simulacion
    charts.py                 <- 3 graficos PNG por analisis
  rag/
    loader.py                 <- Carga .txt desde data/raw/
    chunker.py                <- Chunking por parrafos
    indexer.py                <- ChromaDB indexing
    retriever.py              <- retrieve() con filtro por empresa
    build_index.py            <- Script de construccion del indice
  llm/
    groq_provider.py          <- Proveedor Groq
    prompts.py                <- System + user prompts
    report_verifier.py        <- Filtro post-generacion
    report_generator.py       <- generate_narrative()
    chatbot.py                <- Asistente contextual
  news/
    fetcher.py                <- get_news() via yfinance
    cache.py                  <- Cache JSON local de noticias (TTL 1h)
    schema.py                 <- NewsArticle
```

---

## Requisitos

- Python 3.11 o superior.
- Conexion a internet para yfinance (o usar cache local preexistente).
- Clave Groq opcional para narrativa LLM (gratuita en console.groq.com).

---

## Instalacion

```bash
# Clonar o descomprimir el repositorio
cd Proyecto

# Crear entorno virtual
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux / Mac

# Instalar dependencias
pip install -r requirements.txt
pip install -e .

# Copiar y configurar variables de entorno
cp .env.example .env
# Editar .env con tu clave Groq si quieres activar el LLM
```

**Nota:** despues de modificar modulos internos, ejecutar siempre `pip install -e .` desde el entorno virtual activo para que los cambios sean visibles por Streamlit.

---

## Ejecutar la app web

```bash
streamlit run app.py
```

La app abre en `http://localhost:8501`.

Casos de demo listos (botones en el panel lateral):

| Ticker | Pregunta de demo |
|---|---|
| TSLA | Analiza los principales riesgos del mercado de vehiculos electricos y la exposicion al mercado chino. |
| AAPL | Analiza los principales riesgos de negocio y la exposicion a la cadena de suministro. |

---

## Ejecutar la CLI

```bash
luzia-analyze --ticker AAPL --question "cuales son los principales riesgos" --period 1y

# Forma equivalente:
python -m luzia_finance.main --ticker TSLA --question "riesgos EV y China" --period 1y
```

---

## Activar el LLM (Groq)

1. Crear cuenta gratuita en [console.groq.com](https://console.groq.com).
2. Generar una API key.
3. En `.env`:

```
GROQ_API_KEY=tu_clave_aqui
LLM_PROVIDER=groq
LLM_MODEL=qwen/qwen3-32b
USE_LLM=true
```

El sistema funciona sin LLM (modo template). Si Groq falla, el informe se genera sin narrativa y el chatbot usa respuestas por palabras clave.

---

## Tests

```bash
pytest
```

188 tests. Tiempo aproximado: 40-80 segundos (incluye carga del modelo RAG).

---

## Lint y formato

```bash
python -m ruff check . --select E,F,I
python -m ruff format .
```

---

## Reconstruir el indice RAG

Solo necesario si se añaden o modifican documentos en `data/raw/`:

```bash
python -m luzia_finance.rag.build_index
```

El indice actual cubre: AAPL, MSFT, GOOGL, TSLA (documentos sinteticos de 2023). Precision@5 = 0.83.

---

## Despliegue en Streamlit Community Cloud

1. Subir el repositorio a GitHub (publico o privado).
2. Ir a [share.streamlit.io](https://share.streamlit.io) e iniciar sesion.
3. Nueva app: repositorio → rama `main` → archivo `Proyecto/app.py`.
4. En **Secrets** de la app, configurar:

```toml
GROQ_API_KEY = "tu_clave"
USE_LLM = "true"
LLM_PROVIDER = "groq"
LLM_MODEL = "qwen/qwen3-32b"
LOG_LEVEL = "INFO"
```

5. Los archivos `data/embeddings/` (indice RAG) y `data/cache/` deben estar incluidos en el repositorio para que la app funcione sin regenerarlos. Comprueba que `.gitignore` no los excluya en el despliegue.

---

## Limitaciones conocidas

- Los documentos RAG son sinteticos y no oficiales, creados para el TFM. No representan informacion real de las empresas.
- Los datos de mercado son historicos. No predicen comportamiento futuro.
- No se incluyen datos fundamentales (P/E, deuda, flujo de caja) ni macroeconomicos.
- El chatbot sin LLM activo responde solo preguntas basicas sobre metricas y limitaciones.
- Las noticias via yfinance no siempre estan disponibles para todos los tickers.
- El sistema es un prototipo academico y no esta auditado para uso profesional.

---

## Estructura de datos generados

```
data/
  cache/prices/         <- Series de precios cacheadas (JSON)
  cache/news/           <- Noticias cacheadas (JSON, TTL 1h)
  embeddings/           <- Indice ChromaDB (SQLite)

outputs/
  charts/               <- PNG por ticker y periodo
  reports/              <- Informes Markdown con timestamp
```

---

## Stages del proyecto

| Stage | Contenido |
|---|---|
| 1-3 | Infraestructura, datos de mercado, metricas de riesgo |
| 4 | Graficos matplotlib (Agg) |
| 5 | RAG con ChromaDB y sentence-transformers |
| 6 | LLM con Groq, fallback a template |
| 7 | Evaluacion MVP (eval_mvp.py) |
| 8 | CLI Typer |
| 9 | Interfaz web Streamlit multi-pagina |
| 10 | Chatbot contextual, noticias, historial, consistencia de estado |
| 11 | Cierre tecnico: seguridad, ruff, cache de demo, README |
