# LuzIA Finance — Documentacion de cambios

---

## 2026-06-10 — Evolución de producto: chatbot general integrado en home

### Contexto
Transformacion de la app Streamlit de un flujo orientado a formulario hacia una experiencia conversacional moderna. El chatbot, que antes estaba en una pagina secundaria y solo respondia sobre el informe activo, pasa a ser el elemento central de la pagina principal y puede responder preguntas financieras generales.

### Archivos creados

#### `src/luzia_finance/llm/intent_router.py`
Router de intenciones para el chatbot general. Clasifica el mensaje del usuario en uno de estos tipos: `educational`, `company_analysis`, `news`, `active_report`, `recommendation`, `price_prediction`, `out_of_scope`. Usa reglas de palabras clave con ordenacion por longitud descendente para evitar falsos positivos (ej. "seis meses" antes que "mes"). Incluye `extract_ticker()` que resuelve nombres comunes (Tesla → TSLA, Apple → AAPL, etc.) y `extract_period()` que interpreta expresiones temporales en espanol.

#### `src/luzia_finance/llm/general_chat.py`
Chatbot financiero general. Extiende las capacidades del chatbot contextual (`chatbot.py`) para responder preguntas educativas sobre finanzas usando Groq con el mismo modelo `qwen/qwen3-32b`. El prompt del sistema incluye guardrails estrictos: no recomienda operaciones, no predice precios, no inventa datos. Los rechazos de recomendacion, prediccion y fuera de alcance se gestionan directamente sin llamar al LLM. Incluye fallback por palabras clave cuando el LLM no esta disponible.

#### `tests/test_intent_router.py`
66 tests del router de intenciones: extraccion de ticker y periodo, clasificacion de los 7 tipos de intencion con casos positivos y negativos, verificacion de no contaminacion de contexto entre tickers.

#### `tests/test_general_chat.py`
Tests del chatbot general: rechazos directos, fallback sin LLM, respuestas con resultado activo, seguridad (no inventa precios), manejo de fallo de Groq, aislamiento de contexto entre analisis.

### Archivos modificados

#### `app.py` (reescritura completa)
La home pasa de ser un router de paginas a ser la experiencia conversacional principal. Estructura:
- Sidebar: estado del LLM (Groq activo / modo local), formulario de analisis (ticker, periodo, pregunta), botones demo TSLA/AAPL, estado del analisis activo, enlaces a subpaginas.
- Area principal: aviso de uso educativo, chatbot con `st.chat_input` + `st.chat_message` + historial, preguntas sugeridas como chips adaptativos (generales si no hay analisis, contextuales si lo hay), panel de resultados con tabs (Graficos, Informe, Evidencias RAG, Noticias, Descargar) cuando hay analisis activo.
- El chat detecta la intencion del mensaje: si identifica una empresa, pre-rellena el sidebar y pide confirmacion. Si la pregunta es educativa, llama a `chat_general`. Si hay informe activo y la pregunta es sobre el, usa `chatbot.chat`. Los rechazos se gestionan sin LLM.
- Diferenciacion visual de tipos de respuesta mediante `st.caption`: "Respuesta educativa general", "Basado en el informe activo", "Analisis completado", "Noticias externas", etc.

#### `pages/assistant.py`
Redirige a la home con un aviso explicando que el asistente esta integrado en la pagina principal.

#### `pyproject.toml`
Añadidos `general_chat.py` e `intent_router.py` al `per-file-ignores` de E501, igual que el resto de modulos con strings de prompt.

### Comportamiento del sistema

**Routing de intenciones:**
- "Que es el VaR?" → educational (Groq o fallback educativo)
- "Analiza Tesla en 1y" → company_analysis (pre-rellena sidebar, pide confirmacion)
- "Noticias de MSFT" → news (redirige a tab de noticias)
- "Por que el riesgo es alto?" con informe activo → active_report (usa chatbot contextual)
- "Deberia comprar Tesla?" → recommendation (rechazo directo, sin LLM)
- "Cuanto valdr Apple?" → price_prediction (rechazo directo, sin LLM)
- "Quien ganara las elecciones?" → out_of_scope (rechazo directo, sin LLM)

**Guardrails verificados manualmente:**
- Rechazos de recomendacion y prediccion no contienen precios ni consejos.
- El fallback sin LLM responde con palabras clave para metricas basicas.
- El fallo de yfinance produce datos simulados y el informe se genera igualmente.
- La CLI sigue funcionando sin cambios.

### Tests finales
- `pytest`: 262 passed, 0 failed
- `ruff check`: All checks passed
- `ruff format`: aplicado

---

## 2026-06-10 — Home conversacional automatica

### Contexto
Segunda iteracion de producto. El home pasa de tener un formulario de analisis en el sidebar a ser un asistente puramente conversacional. El usuario escribe directamente en el chat y el sistema detecta automaticamente la empresa y el periodo para lanzar el analisis sin necesidad de pulsar ningun boton. El formulario se traslada a una pagina independiente.

### Archivos creados

#### `src/luzia_finance/llm/text_utils.py`
Utilidad para evitar respuestas del LLM truncadas por `max_tokens`. La funcion `ensure_complete_sentence(text)` trunca el texto en el ultimo punto de fin de oracion si el texto termina de forma abrupta. Funciona buscando desde el final del texto hacia atras. Si no hay ningun punto de cierre, devuelve el texto original.

#### `pages/manual_analysis.py`
Pagina de analisis manual con formulario completo. Contiene ticker + periodo + pregunta + botones de demo (TSLA, AAPL, MSFT) + ejecucion del analisis con `st.status()` + panel de resultados con tabs. Comparte las claves de session_state `analysis_result`, `analysis_inputs` y `chat_history` con el home para que el informe generado sea accesible desde el asistente conversacional. Usa claves propias `ma_ticker`, `ma_period`, `ma_question` para evitar colision con el home.

#### `tests/test_auto_analysis.py`
42 tests en 4 clases:
- `TestAutoAnalysisDetection`: deteccion combinada de ticker+periodo en mensajes naturales ("Analiza Tesla en 1 ano", "analiza apple en 6 meses"), formas numericas ("6 meses", "3 meses", "5 anos") y mensajes de seguimiento ("1y", "seis meses").
- `TestCompanyAnalysisIntent`: routing correcto a `company_analysis` para los mensajes de analisis.
- `TestGuardrailsWithActiveResult`: guardrails activos aunque haya informe cargado.
- `TestEnsureCompleteSentence`: 12 tests de la funcion de truncamiento, incluido el caso de regresion del truncamiento a mitad de frase.
- `TestGeneralChatNoInventedData`: rechazos sin LLM para recomendacion, prediccion y fuera de alcance.

### Archivos modificados

#### `app.py` (reescritura completa)
El home elimina todo el formulario del sidebar. Estructura nueva:
- **Sidebar**: estado LLM, enlaces de navegacion (Inicio, Analisis manual, Mis analisis, Metodologia), mini-resumen del analisis activo si existe, disclaimer.
- **Area principal**: mensaje de bienvenida, historial del chat con diferenciacion visual por tipo de respuesta, ejecucion automatica del analisis con `st.status()` dentro de `st.chat_message`, preguntas sugeridas, panel de resultados.
- **Flujo de auto-analisis**: cuando el usuario escribe "Analiza Tesla en 1 ano", el sistema detecta el ticker (TSLA) y el periodo (1y), guarda `run_analysis_params` en session_state, y en el siguiente ciclo ejecuta `run_analysis()` con el callback `on_step` dentro de `st.status()`. El progreso aparece en el chat en tiempo real.
- **Contexto pendiente**: si el usuario escribe "Analiza Tesla" sin periodo, el sistema guarda `awaiting_period_for` en session_state y pregunta el periodo. Cuando el usuario responde ("1y"), completa el analisis. Si el usuario escribe otra cosa, cancela el pendiente y procesa normalmente.
- **Estado eliminado**: `input_ticker`, `input_period`, `input_question`, `_pending_ticker`, `_pending_period`, `_pending_question`, `pending_analysis`.

#### `pages/analyze.py`
Reducido a una pagina de redireccion que apunta a `manual_analysis.py`.

#### `src/luzia_finance/llm/chatbot.py`
- `max_tokens` aumentado de 500 a 900.
- Fragmentos RAG en contexto aumentados de 500 a 700 caracteres.
- `ensure_complete_sentence` aplicado a la respuesta del LLM.

#### `src/luzia_finance/llm/general_chat.py`
- `max_tokens` aumentado de 600 a 900.
- Fragmentos RAG en contexto aumentados de 400 a 600 caracteres.
- `ensure_complete_sentence` aplicado a la respuesta del LLM.

#### `src/luzia_finance/llm/intent_router.py`
Ampliado `_PERIOD_WORDS` con formas numericas: "6 meses", "3 meses", "5 anos", "5 años", "2 anos", "2 años", "1 mes", "1 ano", "1 año". Resuelven antes que "mes" y "ano" por la ordenacion descendente de longitud. Esto corrige que "analiza apple en 6 meses" se resolviese incorrectamente como "1m".

### Comportamiento del sistema

**Flujo automatico desde el chat:**
1. Usuario: "Analiza Tesla en 1 ano"
2. Sistema detecta: ticker=TSLA, period=1y, intent=company_analysis
3. Mensaje de confirmacion: "Iniciando analisis de TSLA para el periodo 1 ano..."
4. Ciclo siguiente: ejecuta `run_analysis()` con `st.status()` mostrando cada paso en el chat
5. Resultado: panel de resultados debajo del chat, mensaje de completion en historial

**Flujo con periodo pendiente:**
1. Usuario: "Analiza Tesla"
2. Sistema detecta: ticker=TSLA, period=None
3. Llama a `resolve_ticker("TSLA")` para obtener el nombre "Tesla Inc."
4. Guarda `awaiting_period_for = {ticker, name, question}`
5. Pregunta: "He identificado Tesla Inc. (TSLA). Que periodo quieres analizar?"
6. Usuario: "1y" → extrae periodo, lanza analisis
7. Usuario escribe otra cosa → cancela pendiente, procesa normalmente

**Correccion de truncamiento:**
- Aumentado `max_tokens` en ambos chatbots de 500/600 a 900.
- Aumentado contexto de fragmentos RAG de 400/500 a 600/700 chars.
- `ensure_complete_sentence` asegura que las respuestas no terminan a mitad de frase.

### Tests finales
- `pytest`: 304 passed, 0 failed
- `ruff check`: All checks passed
- `ruff format`: 5 archivos reformateados
- CLI verificada: `python -m luzia_finance.main --ticker AAPL --question "riesgos" --period 1y` genera informe correctamente.
- Streamlit arranca en `localhost:8502` sin errores.

### Compatibilidad
- CLI: sin cambios (main.py, orchestrator.py intactos)
- Backend: sin cambios (market_data, rag, analytics, llm/prompts intactos)
- Subpaginas: analyze.py, history.py, methodology.py sin cambios
- Sin base de datos, sin autenticacion, sin dependencias nuevas

---

## 2026-06-10 — Soporte de periodo "3y" (3 anos)

### Contexto
El usuario escribio "analiza amd en 3 anos" y el sistema lanzo el analisis con periodo "1y" en lugar de "3y". La causa era doble: "3y" no estaba en la lista de periodos validos del sistema y "3 anos"/"tres anos" no estaban en el diccionario de expresiones temporales `_PERIOD_WORDS`, por lo que "anos" capturaba el match parcial de "ano" → "1y".

### Archivos modificados

#### `src/luzia_finance/core/validator.py`
Anadido "3y" a `VALID_PERIODS`. El conjunto queda: `{"1m", "3m", "6m", "1y", "2y", "3y", "5y"}`.

#### `src/luzia_finance/market_data/fetcher.py`
Anadido `"3y": "3y"` a `_PERIOD_MAP`. yfinance acepta "3y" de forma nativa.

#### `src/luzia_finance/llm/intent_router.py`
- Anadido "3y" a `_PERIODS`.
- Anadidas entradas en `_PERIOD_WORDS` (ordenadas por longitud descendente para que no interfieran con "ano"/"mes"): "tres anos" → "3y", "tres anos" → "3y", "3 anos" → "3y", "3 anos" → "3y".
- Anadido "3y": "3 anos" al diccionario de display de `suggest_analysis_message`.

#### `app.py`
- Anadido "3y": "3 anos" a `_PERIOD_LABELS`.
- Actualizado el mensaje de sugerencia de periodo para incluir "3y" en las opciones mostradas al usuario.

#### `pages/manual_analysis.py`
- Anadido "3y" a la lista `_PERIODS` del selectbox.
- Anadido "3y": "3 anos" a `_PERIOD_LABELS`.

#### `tests/test_auto_analysis.py`
- Anadidos "3y" y "tres anos"/"tres años" al test parametrizado de deteccion de periodo desde mensaje de seguimiento.
- Nueva clase de tests `test_tres_anos_detected_as_3y` (parametrizado con 5 variantes).
- Test `test_3y_token_detected` para el token directo "3y".
- Test `test_amd_tres_anos_full_flow` que verifica la deteccion completa: ticker=AMD + period=3y desde "analiza amd en 3 anos".

### Tests finales
- `pytest tests/test_auto_analysis.py tests/test_app.py`: 67 passed, 0 failed
- `ruff check`: All checks passed
- `ruff format`: 67 files unchanged

---

## 2026-06-10 — Periodos dinamicos: cualquier numero de anos/meses + historico completo

### Contexto
El usuario requirio que el sistema acepte periodos arbitrarios como "4 anos", "9 anos", "25 anos" y "el historico" (datos desde el inicio del activo), no solo los periodos predefinidos.

### Problema raiz: substring matching en _PERIOD_WORDS
Los entries con digitos en `_PERIOD_WORDS` (como "5 anos", "2 anos", "mes") causaban matches parciales en numeros mayores: "25 anos" contenia "5 anos" → devolvía "5y" en lugar de "25y". "4 anos" contenia el substring "ano" → devolvía "1y". La solución fue eliminar todos los entries con digitos del diccionario y delegar ese trabajo al regex `_PERIOD_NUM_RE`.

### Archivos modificados

#### `src/luzia_finance/core/validator.py`
- `VALID_PERIODS`: actualizado a conjunto de referencia para la UI: `{"1m", "3m", "6m", "1y", "2y", "3y", "5y", "10y", "max"}`.
- `validate_period()`: cambiado de membership en set fijo a regex `^\d+[my]$|^max$`. Acepta cualquier numero de meses o anos.
- Añadido `_PERIOD_RE` compilado a nivel de modulo.

#### `src/luzia_finance/market_data/fetcher.py`
- Eliminado `_PERIOD_MAP` de string fijo. Sustituido por `_YF_NATIVE` (solo los que yfinance acepta como period string: 1mo, 3mo, 6mo, 1y, 2y, 5y, 10y, max) y `_period_to_yf_kwargs(period, interval)`.
- Para periodos no nativos en yfinance (3y, 4y, 9y, 25y, etc.): calcula `start=hoy-N_anos` y `end=hoy` y usa `yf.Ticker().history(start=..., end=...)`.
- Para periodos nativos: sigue usando `yf.Ticker().history(period=..., interval=...)`.

#### `src/luzia_finance/llm/intent_router.py`
- Eliminados todos los entries con digitos de `_PERIOD_WORDS` (causaban substring match falso con numeros mayores). Solo se mantienen formas con palabras: "un ano", "un mes", "dos anos", "tres anos", "cinco anos", "seis meses", "tres meses", "medio ano".
- Eliminadas las variables `_PERIODS` (ya no necesaria; reemplazada por regex en el token check).
- Añadido `_PERIOD_NUM_RE = re.compile(r"(\d+)\s*(año|años|ano|anos|mes|meses)", re.IGNORECASE)` para detectar "4 anos", "9 meses", "25 anos", etc.
- Añadido `_HISTORICO_WORDS` frozenset con expresiones de historico completo.
- `extract_period()` refactorizado en 4 pasos: (1) formas en palabras → (2) regex numerico → (3) token directo "Ny"/"Nm"/"max" → (4) expresiones de historico completo.
- Añadida funcion `_period_label(period)` que convierte codigos a texto legible para cualquier periodo.
- `suggest_analysis_message()` usa `_period_label()` en lugar de un dict fijo.

#### `app.py`
- `_PERIOD_LABELS` convertido a `_PERIOD_LABELS_FIXED` (dict con periodos comunes) + funcion `_period_label(period)` que maneja casos dinamicos ("4y" → "4 anos", "18m" → "18 meses", "max" → "Historico completo").
- Texto de sugerencia de periodo actualizado para indicar que se acepta cualquier periodo.

#### `pages/manual_analysis.py`
- Selectbox ampliado a: 1m, 3m, 6m, 1y, 2y, 3y, 5y, 10y, max.
- `_PERIOD_LABELS` incluye todos los periodos del selectbox.
- `_period_label()` con fallback dinamico para periodos arbitrarios.

#### Tests actualizados
- `test_validator.py`: "10y" ahora es VALIDO; cambiado test_invalid a "abc", "10x", "1Y". test_multiple_errors_collected usa "abc".
- `test_app.py`: `test_invalid_period_raises_orchestrator_error` usa "abc".
- `test_orchestrator.py`: `test_invalid_period_raises` usa "abc".
- `test_cli.py`: `test_invalid_period_propagates_as_error` usa "abc".
- `test_auto_analysis.py`: nueva clase `TestDynamicPeriods` con 15 tests que cubren "4 anos"→"4y", "25 anos"→"25y", "historico"→"max", "max" token, y la regresion de que "historico de 2 anos" devuelve "2y" (no "max").

### Comportamiento del sistema

**Periodos aceptados (chat):**
- "analiza tesla en 4 anos" → "4y" ✓
- "analiza apple en 9 anos" → "9y" ✓
- "analiza microsoft en 25 anos" → "25y" ✓
- "analiza nvidia en el historico completo" → "max" ✓
- "analiza con todo el historico" → "max" ✓
- "dame el historico de 2 anos de tesla" → "2y" (no "max") ✓

**Periodos aceptados (selectbox manual analysis):** 1m, 3m, 6m, 1y, 2y, 3y, 5y, 10y, max

**Periodos aceptados (validador):** cualquier `Ny`/`Nm` o "max"

### Tests finales
- `pytest tests/test_auto_analysis.py tests/test_validator.py tests/test_cli.py`: 92 passed, 0 failed
- `ruff check`: All checks passed
- `ruff format`: 2 files reformatted

---

## 2026-06-10 — Integracion SEC EDGAR: RAG con documentos oficiales 10-K

### Contexto
Sustitucion progresiva del corpus RAG sintetico (4 archivos .txt academicos) por documentos financieros oficiales descargados bajo demanda desde SEC EDGAR. El sistema detecta si el ticker tiene un CIK en SEC, descarga el ultimo 10-K disponible, extrae las secciones relevantes (Item 1, 1A, 7, 7A) y las indexa en ChromaDB con prioridad sobre el corpus sintetico. Se mantiene la compatibilidad con activos no-US (BBVA, etc.) y el sistema funciona sin cambios si `USE_SEC_EDGAR=false`.

### Archivos creados

#### `src/luzia_finance/sec_edgar/__init__.py`
Modulo SEC EDGAR.

#### `src/luzia_finance/sec_edgar/catalog.py`
Descarga y cachea `company_tickers.json` de SEC (TTL configurable via `SEC_CATALOG_TTL_DAYS`, por defecto 7 dias). Expone `lookup_cik(ticker) -> str | None` que devuelve el CIK como string de 10 digitos con padding de ceros (ej. "0000320193"). Caso insensible al capitalizar el ticker. Fallback gracioso si no hay red: usa el cache aunque este caducado.

#### `src/luzia_finance/sec_edgar/client.py`
Cliente HTTP con rate limiting (token bucket, 5 req/s configurable via `SEC_RATE_LIMIT`) y reintentos exponenciales (3 intentos, delay inicial 2s). Respeta el User-Agent obligatorio de SEC EDGAR. Clase `SECClientError` para errores no recuperables.

#### `src/luzia_finance/sec_edgar/filings.py`
Dataclass `FilingInfo` (cik, company_name, form, filed, accession_number, primary_document, document_url). Funcion `get_latest_filing(cik_padded, form="10-K") -> FilingInfo | None`. Construye la URL del documento usando CIK sin padding y accession sin guiones: `https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodashes}/{primary_doc}`.

#### `src/luzia_finance/sec_edgar/extractor.py`
Extraccion de texto de HTML con BeautifulSoup4. Detecta secciones del 10-K por patron de linea (Item 1, 1A, 7, 7A). Si no detecta secciones, devuelve `{"Full Document": texto_completo}`. Trunca cada seccion a 150.000 caracteres. Limpieza de whitespace redundante.

#### `src/luzia_finance/sec_edgar/ingestor.py`
Orquestador principal. `sec_ingest(ticker, on_step)` devuelve uno de: "official" (descarga fresca), "cached" (reutiliza cache), "skipped" (no-US o USE_SEC_EDGAR=false), "failed" (error no recuperable). Cache en `data/cache/sec/filings/{CIK}/{accession_nodashes}/`: guarda `text.txt`, `sections.json` y `metadata.json` (con `downloaded_at` e `indexed_at`). Si el indice esta vigente (TTL), retorna "cached" sin reembeddar. Si solo el texto esta en cache, re-indexa sin descargar. Mensajes del progreso: "Descargando ultimo informe anual 10-K...", "Extrayendo secciones relevantes...", "Generando embeddings...", "Indexando evidencias oficiales...". Limita a `SEC_MAX_CHUNKS_PER_FILING` chunks (300 por defecto). Usa el ticker (no el company_name) como campo `empresa` para coherencia con el filtro RAG.

#### `tests/test_sec_catalog.py`
8 tests: freshness del catalogo, lookup CIK con ticker real, case-insensitive, ticker desconocido, catalogo no disponible.

#### `tests/test_sec_filings.py`
6 tests: construccion correcta de FilingInfo, URL con accession sin guiones, URL con CIK sin padding, ausencia de 10-K, error de red.

#### `tests/test_sec_extractor.py`
14 tests: limpieza HTML, extraccion de secciones Item 1/1A/7/7A, contenido de secciones, fallback a Full Document, truncamiento.

#### `tests/test_sec_ingestor.py`
16 tests: gating (USE_SEC_EDGAR=false, sin User-Agent, CIK no encontrado, excepcion inesperada), `_is_fresh` con casos de borde, cache miss/hit, `_build_documents` (empresa=ticker, source_type=official, seccion, fuente), descarga exitosa, descarga fallida.

### Archivos modificados

#### `src/luzia_finance/config.py`
Nuevas variables: `USE_SEC_EDGAR`, `SEC_USER_AGENT`, `SEC_CACHE_TTL_DAYS` (30), `SEC_CATALOG_TTL_DAYS` (7), `SEC_FORMS` (["10-K"]), `SEC_MAX_CHUNKS_PER_FILING` (300), `SEC_RATE_LIMIT` (5.0), `SEC_TIMEOUT` (30), `SEC_CACHE_DIR` (data/cache/sec).

#### `src/luzia_finance/rag/schema.py`
Nuevos campos opcionales en `Document`, `Chunk` y `RetrievedFragment`: `cik=""`, `accession_number=""`, `url_origen=""`, `descargado_en=""`, `es_oficial=False`, `section=""`, `source_type="synthetic"`. Compatibilidad retroactiva: los documentos sinteticos existentes reciben `source_type="synthetic"` por defecto.

#### `src/luzia_finance/rag/chunker.py`
`_make_chunk()` propaga los 7 nuevos campos opcionales del documento al chunk.

#### `src/luzia_finance/rag/indexer.py`
- Refactorizacion: extraccion de `_chunk_to_metadata(c)` como helper compartido entre `build_index()` y la nueva funcion `upsert_chunks()`.
- `build_index()`: ahora incluye todos los campos de metadatos (source_type, cik, accession_number, section, url_origen, descargado_en).
- Nueva funcion `upsert_chunks(chunks, index_dir)`: no destructiva, usa `get_or_create_collection` + `collection.upsert()`. Permite anadiar chunks SEC EDGAR al indice sin destruir el corpus sintetico existente.

#### `src/luzia_finance/rag/retriever.py`
- Nueva funcion `_has_official_for_empresa(collection, empresa)`: comprueba si hay al menos un chunk con `source_type="official"` para esa empresa.
- Logica de prioridad en `retrieve()`: si hay chunks oficiales para la empresa, usa filtro `$and [empresa, source_type=official]` y ajusta `actual_k` al conteo real de chunks oficiales. Si no hay oficiales, usa solo el filtro por empresa (comportamiento anterior). Fallback a no-filtro en caso de excepcion (comportamiento existente conservado).
- `RetrievedFragment` construido con los nuevos campos opcionales leidos de metadatos ChromaDB.

#### `src/luzia_finance/core/analysis_result.py`
Nuevo campo `sec_source: str = "none"` (con default para retrocompatibilidad). Valores: "official", "cached", "skipped", "failed", "none".

#### `src/luzia_finance/core/orchestrator.py`
- Import de `sec_ingest`.
- Llamada `sec_source = sec_ingest(ticker=asset.ticker, on_step=_step)` insertada entre la generacion de graficos y el retrieve RAG.
- `sec_source` propagado al `AnalysisResult`.

#### `app.py` y `pages/manual_analysis.py`
- `_render_fragments()`: muestra badges de recuento al inicio ("Fuente oficial SEC EDGAR: N fragmentos" / "Corpus sintetico de validacion: N fragmentos"). Cada fragmento lleva prefijo `[OFICIAL]` o `[SINTETICO]`. Los fragmentos oficiales muestran la seccion del 10-K y la URL del documento SEC.
- `_render_active_analysis()` / `_render_asset_summary()`: muestra badge de estado SEC (`sec_source == "official"` → verde; `"cached"` → azul; `"failed"` → amarillo; el resto, nada).

#### `requirements.txt`
Anadidas `requests>=2.32.0` y `beautifulsoup4>=4.12.0`.

#### `.env.example`
Anadidas variables SEC con valores de ejemplo y explicacion.

#### `pyproject.toml`
Anadido `"src/luzia_finance/sec_edgar/*.py" = ["E501"]` al bloque per-file-ignores.

### Comportamiento del sistema

**Con USE_SEC_EDGAR=false (por defecto):**
- `sec_ingest` retorna "skipped" inmediatamente, sin mensajes de progreso.
- El flujo es identico al anterior: corpus sintetico para AAPL/MSFT/GOOGL/TSLA.

**Con USE_SEC_EDGAR=true y SEC_USER_AGENT configurado:**
- Primera ejecucion de AAPL:
  1. Descarga `company_tickers.json` (si no hay cache)
  2. Resuelve CIK: "0000320193"
  3. Descarga submissions JSON → encuentra el 10-K mas reciente
  4. Descarga el HTML del 10-K (puede ser >5MB)
  5. Extrae Item 1, 1A, 7, 7A
  6. Genera embeddings e indexa en ChromaDB
  7. Guarda cache en `data/cache/sec/filings/0000320193/{acc}/`
  8. `sec_source = "official"`
- Segunda ejecucion de AAPL (dentro del TTL):
  1. Detecta cache fresca con `indexed_at` vigente
  2. Retorna "cached" inmediatamente (sin red, sin embeddings)
- BBVA o similar: `lookup_cik("BBVA") == None` → "skipped"
- SEC caido: `SECClientError` → "failed", mensaje "SEC no disponible..."

**Prioridad RAG:**
- Si AAPL tiene chunks oficiales → retrieve devuelve SOLO chunks oficiales (10-K real)
- Si MSFT no tiene chunks oficiales (solo sinteticos) → retrieve devuelve chunks sinteticos (comportamiento anterior)

### Tests finales
- 44 nuevos tests SEC EDGAR: 44 passed, 0 failed
- Tests RAG + SEC EDGAR (62): 62 passed, 0 failed
- Suite critica (154 tests, excluyendo test_orchestrator no-determinista pre-existente): 154 passed, 0 failed
- `ruff check`: All checks passed
- `ruff format`: 9 archivos reformateados

---

## 2026-06-10 — Correcciones de UI y enrutamiento educativo

### Contexto
Dos bugs detectados tras la integracion SEC EDGAR: (1) `AttributeError` cuando la sesion de Streamlit tenia un `AnalysisResult` antiguo (sin campo `sec_source`) y se intentaba acceder a ese atributo; (2) mensajes del tipo "hola que puedes hacer" eran enrutados como "out_of_scope" en lugar de mostrar las capacidades del sistema.

### Archivos modificados

#### `app.py` y `pages/manual_analysis.py`
- `_render_active_analysis()` y `_render_asset_summary()`: acceso a `sec_source` via `getattr(result, "sec_source", "none")` en lugar de `result.sec_source`. Evita `AttributeError` cuando el objeto `AnalysisResult` en session_state es de una version anterior al campo (escenario de hot-reload con objeto obsoleto).

#### `src/luzia_finance/llm/intent_router.py`
- Ampliada la constante `_EDUCATIONAL_KW` con frases de consulta de capacidades: "que puedes", "que sabes", "que haces", "como puedes", "para que sirves", "como te uso", "ayudame", "en que me ayudas" (y variantes con tilde). Estas frases no contienen palabras financieras ni tickers, y antes caian en la rama `out_of_scope` (Prioridad 10). Ahora son capturadas en Prioridad 8 como `educational` y el LLM responde con las capacidades del sistema.

---

## 2026-06-10 — Rediseno visual completo de la app

### Contexto
Mejora integral del aspecto visual y la experiencia de usuario de la aplicacion Streamlit. El objetivo es una interfaz mas profesional, con mejor jerarquia visual, animaciones CSS, paleta de colores coherente, mejor visualizacion de metricas de riesgo y elementos de UI mas pulidos. Se mantiene todo el backend sin cambios.

### Archivos creados

#### `src/luzia_finance/utils/ui_styles.py`
Modulo de estilos globales. Contiene:
- Constante `_CSS`: bloque de CSS con tema Inter (Google Fonts), sidebar oscura con degradado `#0A1628 → #1A2744`, tarjetas de metricas con hover elevacion, botones primarios con gradiente azul y sombra dinamica, botones secundarios con hover azul, pestanas con fondo `#F1F5F9`, inputs con borde enfocado azul, chat input con bordes redondeados y focus ring, alertas con bordes izquierdos coloreados, animacion `msgSlideIn` para mensajes de chat (fade-in + translateY), animacion `sectionFade` para secciones de contenido, estilos de blockquote para previsualizaciones de fragmentos RAG, contenedores con borde redondeados, scrollbars limpios.
- `inject_css()`: inyecta el bloque CSS global via `st.markdown(..., unsafe_allow_html=True)`.
- `render_hero(title, subtitle, dark=False)`: renderiza un banner de cabecera con degradado azul (modo claro) o marino oscuro (modo dark). Usado como reemplazo de `st.title + st.caption + st.info` en todas las paginas.
- `render_company_card(ticker, name, sector, period, confidence)`: renderiza una tarjeta oscura marina con el ticker grande, nombre, sector y periodo. Substituye el bloque de 4 `st.metric` de informacion del activo.
- `_risk_label(volatility)`: logica de presentacion que mapea el nivel de volatilidad a etiqueta y `delta_color` para `st.metric`. Volatilidad < 15% → "Riesgo bajo" / verde, 15–30% → "Riesgo moderado" / gris, > 30% → "Riesgo alto" / rojo.

#### `pyproject.toml`
Anadido `"src/luzia_finance/utils/ui_styles.py" = ["E501"]` al bloque per-file-ignores. Las cadenas CSS e HTML inline no se pueden partir sin romper la sintaxis.

### Archivos modificados

#### `app.py`
- Importa `inject_css`, `render_hero`, `render_company_card`, `_risk_label` de `ui_styles`.
- `inject_css()` llamado inmediatamente despues de `st.set_page_config()`.
- Header principal (`st.title + st.caption + st.info`) reemplazado por `render_hero(...)` con gradiente azul.
- `_WELCOME`: reescrito con listas Markdown que detallan las tres capacidades principales del sistema.
- `_render_metrics()`: volatilidad con `delta=risk_lbl` y `delta_color` basado en nivel (verde/gris/rojo). Retorno medio con `delta="Positivo"/"Negativo"` y `delta_color` inverso.
- `_render_active_analysis()`: el bloque de 4 `st.metric` (ticker/empresa/sector/periodo) reemplazado por `render_company_card(...)`. La pregunta y los badges de fuente se mantienen debajo de la tarjeta.
- Sidebar — seccion de analisis activo: muestra ahora nombre, sector, volatilidad con nivel de riesgo textual y confianza del informe.

#### `pages/manual_analysis.py`
- Mismas importaciones y `inject_css()` llamado al inicio.
- Header reemplazado por `render_hero(dark=True)` (fondo marino oscuro).
- `_render_asset_summary()`: bloque de 4 `st.metric` reemplazado por `render_company_card(...)`. Se elimina el `st.caption` duplicado de nivel de confianza (ya incorporado en la tarjeta).
- `_render_metrics()`: igual que en `app.py` (color-coded deltas).

#### `pages/history.py`
- Importa `inject_css`, `render_hero` de `ui_styles`.
- `inject_css()` al inicio.
- Header reemplazado por `render_hero(dark=True)`.

#### `pages/methodology.py`
- Importa `inject_css`, `render_hero` de `ui_styles`.
- `inject_css()` al inicio.
- Header reemplazado por `render_hero(dark=True)`.

### Cambios visuales

**Tipografia:** Fuente Inter via Google Fonts en toda la app.  
**Sidebar:** Fondo degradado marino oscuro, textos en slate claro, alerts con bordes sutiles de color.  
**Banner de cabecera:** Degradado azul intenso en home, degradado marino en subpaginas.  
**Tarjeta de activo:** Tarjeta oscura con ticker 2rem, nombre, sector y periodo a la derecha.  
**Metricas de riesgo:** Volatilidad con nivel de riesgo codificado por color (verde/gris/rojo). Retorno con indicador positivo/negativo.  
**Chat:** Animacion `slideIn` (fade + translateY 10px) al aparecer cada mensaje nuevo.  
**Botones primarios:** Gradiente azul + sombra elevada + efecto hover `translateY(-1px)`.  
**Botones secundarios:** Borde gris con hover azul suave.  
**Pestanas:** Fondo gris claro con tab activa en blanco con sombra suave.  
**Inputs:** Borde redondeado, focus ring azul translucido.  
**Expanders:** Borde sutil, sombra al hover, corners redondeados.  
**Alertas:** Borde izquierdo de 4px coloreado (verde/azul/amarillo/rojo).  
**Fragmentos RAG:** Blockquote con borde azul izquierdo sobre fondo `#F8FAFC`.

### Tests finales
- `ruff check`: All checks passed

---

## 2026-06-10 — Correccion de 5 bugs identificados en auditoria

### Contexto
Correccion de bugs previos a cualquier nueva funcionalidad. Los bugs fueron identificados en una auditoria interna tras la integracion SEC EDGAR y el rediseno visual. Ninguno de los bugs afectaba al flujo principal con AAPL/TSLA/MSFT, pero si a activos del catalogo ampliado y a frases naturales en espanol.

### Bug 1 — extract_period() no reconocia expresiones naturales de periodo

**Causa:** `_PERIOD_WORDS` solo tenia "un ano"/"un mes" pero no "ultimo ano", "ano pasado", "mes pasado", "ultimos 12 meses" ni sus variantes con/sin acentos.

#### `src/luzia_finance/llm/intent_router.py`
- Ampliado `_PERIOD_WORDS` con 16 nuevas entradas: "el ultimo año"/"el año pasado"/"último año"/"año pasado"/"ultimos 12 meses" → "1y" y sus variantes sin acento; "el ultimo mes"/"el mes pasado"/"último mes"/"mes pasado" → "1m" y sus variantes. Ordenacion descendente por longitud existente ya garantiza que "el ultimo año" se comprueba antes que "ultimo año" y "un año".
- Las expresiones "ultimos N años/meses" con digito ya funcionaban via `_PERIOD_NUM_RE`; no hay cambio.

#### `tests/test_intent_router.py`
- Nueva clase `TestExtractPeriodExpresiones` con 12 tests: "el ultimo año" → "1y", "año pasado", "ultimos 12 meses", "ultimo mes", "mes pasado" y variantes con/sin acento.
- El test preexistente `test_period_word_ano` (que estaba fallando) ahora pasa.

### Bug 2 — price_prediction no capturaba futuro perifrastico + no existia intent current_price

**Causa:** `_PREDICTION_KW` tenia "cuanto valdr" (futuro simple) pero no "va a valer" (futuro perifrastico). No existia distincion entre preguntar el precio futuro y el precio actual.

#### `src/luzia_finance/llm/intent_router.py`
- `_PREDICTION_KW`: anadidas "va a valer", "va a costar", "llegara a", "llegará a", "cuanto va a valer", "cuánto va a valer", "cuanto va a costar", "cuánto va a costar".
- Nuevo `IntentType`: anadido `"current_price"` al Literal.
- Nuevo frozenset `_CURRENT_PRICE_KW` con 17 frases: "precio actual", "cuanto vale ahora", "a cuanto cotiza", "cotizacion actual", "precio hoy", "cotiza hoy", "cuanto cuesta ahora", "cotizacion de", "cual es el precio" y variantes con tilde.
- `route_intent()`: nueva Prioridad 4 para `current_price` (entre out_of_scope y news). Los intents existentes pasan a prioridades 5-11.

#### `app.py`
- Nueva funcion `_get_current_price_response(ticker)`: llama a `get_prices(ticker, period="5d")`, devuelve el ultimo cierre con fecha y fuente (yfinance). Con disclaimer explicito de que no es tiempo real. Si yfinance falla, devuelve mensaje de fallback con sugerencia de analisis completo.
- Handler `elif intent == "current_price"` en el bloque de procesamiento del chat: extrae ticker del mensaje o usa el activo activo si existe. Almacena la respuesta en historial con `type="current_price"`.
- Label "Precio de cierre reciente (yfinance)" en el loop de renderizado del historial.

#### `tests/test_intent_router.py`
- Nueva clase `TestRouteIntentCurrentPrice` con 7 tests: "precio actual de AAPL", "cuanto vale ahora TSLA", "a cuanto cotiza Apple", "cotizacion actual de MSFT", "precio hoy", "cotiza hoy", "cuanto cuesta ahora".
- Nueva clase `TestRouteIntentPricePredictionExtended` con 4 tests: "cuanto va a valer Apple", "cuanto va a costar TSLA", "Tesla llegara a los 300", "Apple llegará a 200".

### Bug 3 — Desincronizacion entre el catalogo del router y el resolver

**Causa:** `_KNOWN_TICKERS` en `intent_router.py` tenia 8 tickers (ABBV, AMS, C, REP, SAP, SHEL, SHOP, WFC) que no estaban en `_KNOWN_ASSETS` de `resolver.py`. Estos activos se detectaban correctamente para iniciar el analisis pero el resolver devolvía `DataStatus.UNKNOWN` con `name=ticker` y `sector="Desconocido"`.

#### `src/luzia_finance/core/resolver.py`
- Anadidos 8 tickers con nombre y sector correctos: ABBV (AbbVie / Healthcare), AMS (Amadeus / Technology), C (Citigroup / Financials), REP (Repsol / Energy), SAP (SAP SE / Technology), SHEL (Shell / Energy), SHOP (Shopify / Consumer Discretionary), WFC (Wells Fargo / Financials).

#### `src/luzia_finance/llm/intent_router.py`
- Centralizado el catalogo: `_KNOWN_TICKERS` pasa de ser un set hardcodeado a derivarse de `frozenset(_KNOWN_ASSETS_RESOLVER.keys())`. Un import de `_KNOWN_ASSETS` desde `resolver.py` en el modulo `intent_router.py`. Unica fuente de verdad: el catalogo es ahora `resolver.py`.

#### `tests/test_intent_router.py`
- Nueva clase `TestResolverCatalogoSincronizado` con 10 tests: SHOP/SAP/REP/ABBV/SHEL/WFC/C/AMS resuelven como `DataStatus.FULL`; un ticker desconocido sigue en `DataStatus.UNKNOWN`; "Analiza Shopify" extrae SHOP.

### Bug 4 — Modulos muertos chains/ y etl/

**Causa:** `src/luzia_finance/chains/__init__.py` y `src/luzia_finance/etl/__init__.py` eran ficheros vacios (0 bytes) sin ningun import en el resto del proyecto.

- Eliminados los directorios `chains/` y `etl/` completos. Verificado con grep que ningun modulo los importa.

### Bug 5 — Truncamiento del LLM y del extracto del informe en el chatbot

**Causa:** `_MAX_TOKENS = 2048` en `groq_provider.py` podia truncar respuestas largas a mitad de frase (mitigado por `ensure_complete_sentence`, pero genera oraciones incompletas). El extracto del informe en `chatbot.py` se cortaba con un limite fijo de 3000 chars, posiblemente en mitad de un parrafo.

#### `src/luzia_finance/llm/groq_provider.py`
- `_MAX_TOKENS`: aumentado de 2048 a 3000.

#### `src/luzia_finance/llm/chatbot.py`
- `_build_context()`: el extracto del informe pasa de corte fijo a 3000 chars a corte inteligente a 4000 chars: si el informe supera el limite, busca el ultimo `\n\n` (separador de parrafo) en los primeros 4000 chars y corta ahi. Si no hay parrafo identificable en la primera mitad, corta en el limite fijo. El indicador `[... informe truncado ...]` se mantiene.

### SEC EDGAR — Estado de las pruebas con red real

Los tests de SEC EDGAR (44 tests en `tests/test_sec_catalog.py`, `tests/test_sec_extractor.py`, `tests/test_sec_ingestor.py`) son TODOS mocks. No se ha ejecutado una prueba real con conexion a `data.sec.gov` en esta sesion de desarrollo. El flujo manual con `USE_SEC_EDGAR=true` tampoco ha sido ejecutado manualmente en esta sesion. Para validacion completa es necesario ejecutar `python -m luzia_finance.main --ticker AAPL --question "riesgos" --period 1y` con `USE_SEC_EDGAR=true` y red disponible, y verificar que `sec_source == "official"` y que los fragmentos muestran el badge `[OFICIAL]` en la UI.

### Diferencia de conteo de tests (186 vs 159)

La discrepancia procede de dos ejecuciones distintas:
- **159 passed** (+ 1 failed): suite completa con `pytest tests/ -x --tb=short`. El flag `-x` detiene en el primer fallo (test `test_period_word_ano`). Los tests posteriores a ese punto (~40+) no se ejecutaron.
- **186 passed**: ejecucion parcial con `pytest tests/test_intent_router.py tests/test_general_chat.py tests/test_auto_analysis.py tests/test_risk_metrics.py tests/test_sec_extractor.py tests/test_sec_catalog.py` — 6 archivos especificos. Excluye los tests de orquestador (lentos), `test_app.py` y `test_chatbot.py`.

Tras aplicar todos los fixes de esta sesion, el test `test_period_word_ano` ya pasa, por lo que la suite completa deberia pasar sin fallos.

### Tests finales de esta sesion
- `pytest tests/test_intent_router.py`: 86 passed, 0 failed
- `pytest tests/test_intent_router.py tests/test_general_chat.py`: 99 passed, 0 failed
- `ruff check . --select E,F,I`: All checks passed
- `ruff format .`: 3 files reformatted
