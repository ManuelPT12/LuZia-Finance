# CLAUDE.md — LuzIA Finance TFM

## Objetivo del proyecto

LuzIA Finance es un MVP de TFM. El objetivo es construir un agente local de soporte a la decisión financiera que combine:

- Recuperación documental mediante RAG.
- Datos financieros estructurados mediante APIs.
- Métricas estadísticas básicas de riesgo.
- Gráficos explicativos.
- Informe final estructurado, verificable y prudente.

El sistema no debe hacer predicción de precios, recomendación automática de inversión ni tomar decisiones autónomas.

## Alcance del MVP

El MVP debe analizar una empresa o activo financiero a partir de una consulta del usuario y generar un informe preliminar con:

- Contexto del activo.
- Evidencias documentales citadas.
- Datos de mercado.
- Métricas de riesgo.
- Gráficos.
- Riesgos identificados.
- Incertidumbres.
- Nivel de confianza.
- Limitaciones explícitas.

## Principios de desarrollo

- Priorizar un MVP funcional antes que una arquitectura perfecta.
- Implementar por stages pequeños y verificables.
- No añadir módulos nuevos sin justificar que son necesarios para el MVP.
- Evitar sobreingeniería.
- Mantener código simple, testeable y documentado.
- No usar emojis.
- No añadir prints excesivos.
- Usar logging en lugar de prints.
- No generar comentarios obvios en el código.
- No inventar datos financieros.
- No generar recomendaciones de inversión.
- Separar claramente evidencia, análisis e incertidumbre.

## Estilo de código

- Python claro y modular.
- Funciones pequeñas.
- Type hints cuando aporten claridad.
- Errores controlados.
- Configuración mediante `.env`.
- Rutas centralizadas en `config.py`.
- Tests para cada módulo importante.

## Flujo funcional obligatorio

1. Recibir consulta del usuario.
2. Validar entrada.
3. Identificar empresa o activo.
4. Recuperar documentación relevante si existe.
5. Obtener datos de mercado.
6. Calcular métricas de riesgo.
7. Generar gráficos.
8. Crear informe estructurado.
9. Verificar coherencia y limitaciones.
10. Guardar outputs.

## Restricciones

- No construir interfaz web hasta que el flujo por CLI funcione.
- No añadir login, usuarios, dashboards complejos ni bases de datos externas en el MVP.
- No implementar trading, señales de compra/venta ni predicción de precio.
- No depender de datos que no puedan cachearse o versionarse.
- No avanzar al siguiente stage si el anterior no tiene prueba mínima funcionando.

## Comandos esperados

- Ejecutar app: `python -m luzia_finance.main`
- Ejecutar tests: `pytest`
- Formatear: `ruff format .`
- Lint: `ruff check .`

## Documentos de referencia

- `docs/00_project_brief.md`
- `docs/01_mvp_scope.md`
- `docs/02_functional_flow.md`
- `docs/03_roadmap.md`
- `docs/04_acceptance_criteria.md`

## Documentacíon
- Crea un archivo doumentación que irás documentando lo que haces por prompt y poniendo la fecha y hora de cuando lo has hecho y explicando lo que haces por archivo