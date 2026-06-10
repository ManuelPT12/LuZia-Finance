# LuzIA Finance — MVP Scope

## Que incluye el MVP

### Datos de entrada

**Documentales no estructurados** (recopilados y almacenados localmente):
- Informes anuales y trimestrales de empresas.
- Resultados financieros y comunicados oficiales.
- Noticias economicas relevantes relacionadas con las empresas analizadas.

**Financieros estructurados** (via APIs publicas):
- Precios historicos de los activos.
- Ratios financieros basicos.
- Indicadores macroeconomicos generales.

**Del usuario** (via CLI):
- Empresa o activo a analizar (ticker).
- Tipo de analisis solicitado (riesgos, situacion general, contexto).
- Horizonte temporal aproximado.

Todos los datos estaran controlados y versionados para garantizar la reproducibilidad.

### Procesamiento

- Validacion de entrada: ticker valido, pregunta coherente, empresa identificable.
- RAG retriever: busca fragmentos relevantes en el vectorstore local.
- Data providers: obtiene precios historicos cacheados de yfinance.
- Analytics: calcula metricas de riesgo y genera graficos.
- Generacion de informe: LLM integra contexto RAG + metricas + pregunta.
- Verificacion de coherencia: detecta afirmaciones sin respaldo y ajusta nivel de confianza.

### Salidas por run

```
outputs/reports/<ticker>__<periodo>__<timestamp>/
├── report.md         <- informe en Markdown
├── report.pdf        <- exportacion PDF (si es posible en MVP)
└── charts/
    ├── price.png
    ├── return_hist.png
    └── drawdown.png
```

### Contenido del informe

- Resumen ejecutivo.
- Contexto documental con evidencias citadas (fuente y fragmento).
- Datos de mercado del periodo.
- Metricas de riesgo: volatilidad historica, VaR 95% (historico y parametrico), drawdown maximo.
- Graficos adjuntos.
- Riesgos identificados.
- Incertidumbres explicitas.
- Nivel de confianza (Alto / Medio / Bajo) acorde a la calidad de los datos.
- Limitaciones del analisis.

### Modulo de feedback (opcional)

Al final del flujo CLI, el usuario puede indicar si el informe ha sido util (valoracion 1-5 + comentario libre). Se persiste en `logs/feedback.jsonl`.

## Que NO incluye el MVP

- Interfaz web o dashboard.
- Autenticacion de usuarios.
- Prediccion de precios.
- Senales de compra/venta.
- Base de datos externa (todo ficheros locales).
- Datos en tiempo real (se usa cache).
- Empresas no identificables sin descripcion adicional del usuario.

## Casos de uso objetivo

El MVP se probara con 3 empresas:
1. Empresa grande con datos abundantes (ej. AAPL).
2. Empresa mediana con datos disponibles.
3. Empresa poco conocida o sin datos suficientes (para probar el flujo de datos limitados).

## Comandos MVP

```bash
# Ejecutar analisis completo
luzia-analyze --ticker AAPL --question "cuales son los principales riesgos" --period 1y

# ETL: descargar precios
python etl/fetch_prices.py --ticker AAPL --period 1y

# ETL: descargar documentos SEC
python etl/fetch_sec_docs.py --ticker AAPL

# ETL: construir vectorstore
python etl/build_vectorstore.py --ticker AAPL

# Tests
pytest

# Lint / formato
ruff check .
ruff format .
```
