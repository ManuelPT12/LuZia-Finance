"""ToolExecutor: ejecuta las ToolCall de un Plan contra el ToolRegistry.

Solo ejecuta herramientas registradas. Emite ProgressEvent por cada paso. Si una
herramienta critica falla, aborta el resto del plan; si una no critica falla,
degrada y continua. No ejecuta codigo arbitrario.
"""

from __future__ import annotations

import logging
from typing import Callable

from luzia_finance.agents.schemas import (
    Plan,
    ProgressEvent,
    ToolCall,
    ToolResult,
)
from luzia_finance.agents.tools import get_tool

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[ProgressEvent], None]


def execute_plan(
    plan: Plan,
    on_progress: ProgressCallback | None = None,
) -> list[ToolResult]:
    """Ejecuta las herramientas del plan en orden y devuelve sus resultados."""
    results: list[ToolResult] = []

    def _emit(event: ProgressEvent) -> None:
        logger.info("[%s] %s (%s)", event.stage, event.message, event.status)
        if on_progress is not None:
            on_progress(event)

    for call in plan.tools:
        _emit(
            ProgressEvent(
                stage="tool",
                message=f"Ejecutando {call.name}...",
                status="running",
                tool_name=call.name,
            )
        )
        result = _run_call(call)
        results.append(result)

        if result.success:
            _emit(
                ProgressEvent(
                    stage="tool",
                    message=f"{call.name} completado.",
                    status="success",
                    tool_name=call.name,
                )
            )
            continue

        # Fallo: distinguir critico (aborta) de no critico (degrada).
        if call.critical:
            _emit(
                ProgressEvent(
                    stage="tool",
                    message=f"{call.name} fallo (critico): {result.error}",
                    status="error",
                    tool_name=call.name,
                )
            )
            logger.warning(
                "Herramienta critica %s fallo, abortando plan: %s",
                call.name,
                result.error,
            )
            break

        _emit(
            ProgressEvent(
                stage="tool",
                message=f"{call.name} no disponible, se continua sin ello.",
                status="warning",
                tool_name=call.name,
            )
        )

    return results


def _run_call(call: ToolCall) -> ToolResult:
    """Ejecuta una unica ToolCall capturando errores inesperados."""
    adapter = get_tool(call.name)
    if adapter is None:
        return ToolResult(
            tool_name=call.name,
            success=False,
            error=f"Herramienta '{call.name}' no registrada.",
        )
    try:
        return adapter(call.args)
    except Exception as exc:  # noqa: BLE001 - frontera del executor
        logger.exception("Error inesperado ejecutando %s", call.name)
        return ToolResult(
            tool_name=call.name,
            success=False,
            error=f"Error inesperado en {call.name}: {exc}",
        )
