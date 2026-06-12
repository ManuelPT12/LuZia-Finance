"""Orquestacion del turno de comparacion para la UI.

Encapsula la decision del ConversationAgent y la ejecucion via ToolExecutor para
que la pagina de Streamlit solo aplique el resultado a session_state. Es codigo
puro y testeable: no importa Streamlit.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Callable

from luzia_finance.agents.conversation_agent import ConversationState, handle_turn
from luzia_finance.agents.schemas import ProgressEvent
from luzia_finance.agents.tool_executor import execute_plan
from luzia_finance.comparison.schema import ComparisonResult
from luzia_finance.comparison.service import summarize_metric

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[ProgressEvent], None]


def join_tickers(items: list[str]) -> str:
    """Une activos de forma natural: 'A', 'A y B', 'A, B y C'."""
    items = list(items)
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return f"{', '.join(items[:-1])} y {items[-1]}"


# Etiquetas amigables por herramienta para el progreso (pasos reales, no ficticios).
TOOL_PROGRESS_LABELS = {
    "resolve_assets": "Resolviendo activos...",
    "compare_assets": "Consultando series históricas, alineando sesiones y calculando métricas...",
    "render_charts": "Generando visualizaciones...",
}


@dataclass
class ComparisonTurn:
    """Resultado de procesar un turno de comparacion."""

    response: str
    response_type: str
    comparison_result: ComparisonResult | None
    assets: list[str] = field(default_factory=list)
    period: str | None = None
    chart_types: list[str] = field(default_factory=list)
    ran_tools: bool = False
    is_error: bool = False
    awaiting_comparison_assets: list[str] = field(default_factory=list)


def process_comparison_turn(
    user_input: str,
    *,
    has_active_result: bool,
    active_comparison_result: ComparisonResult | None,
    assets: list[str],
    period: str | None,
    chart_types: list[str],
    awaiting_comparison_assets: list[str] | None = None,
    on_progress: ProgressCallback | None = None,
) -> ComparisonTurn | None:
    """Procesa un turno; devuelve None si no es un turno de comparacion.

    Si devuelve None, la pagina debe seguir su flujo normal (educativo, analisis, etc.).
    """
    state = ConversationState(
        has_active_result=has_active_result,
        has_active_comparison=active_comparison_result is not None,
        comparison_assets=list(assets),
        comparison_period=period,
        comparison_chart_types=list(chart_types),
        awaiting_comparison_assets=list(awaiting_comparison_assets or []),
    )
    decision = handle_turn(user_input, state)
    plan = decision.plan

    if plan.intent != "company_comparison":
        return None

    # 1. Pregunta de ranking sobre la comparacion activa.
    if decision.answer_from_context_metric:
        metric = decision.answer_from_context_metric
        plan_tool_names = {t.name for t in plan.tools}
        # 1a. La pregunta implica otro periodo: recalcular y responder sobre el nuevo.
        if "compare_assets" in plan_tool_names:
            results = execute_plan(plan, on_progress=on_progress)
            compare_res = next(
                (r for r in results if r.tool_name == "compare_assets"), None
            )
            if compare_res is None or not compare_res.success:
                err = (
                    compare_res.error
                    if compare_res
                    else "No se pudo recalcular la comparación."
                )
                return ComparisonTurn(
                    response=f"No pude recalcular la comparación: {err}",
                    response_type="error",
                    comparison_result=active_comparison_result,
                    assets=assets,
                    period=period,
                    chart_types=chart_types,
                    ran_tools=True,
                    is_error=True,
                )
            new_result: ComparisonResult = compare_res.data
            new_result.chart_types = list(plan.chart_types) or list(chart_types)
            return ComparisonTurn(
                response=summarize_metric(new_result, metric),
                response_type="company_comparison",
                comparison_result=new_result,
                assets=[a.ticker for a in new_result.assets],
                period=new_result.requested_period or new_result.period,
                chart_types=new_result.chart_types,
                ran_tools=True,
            )
        # 1b. Mismo periodo: responder desde la comparacion activa (sin tools).
        if active_comparison_result is not None:
            return ComparisonTurn(
                response=summarize_metric(active_comparison_result, metric),
                response_type="company_comparison",
                comparison_result=active_comparison_result,
                assets=assets,
                period=period,
                chart_types=chart_types,
                ran_tools=False,
            )

    # 2. Aclaracion (falta periodo, <2 activos, >4 activos, que activo anadir).
    if plan.clarification_needed:
        return ComparisonTurn(
            response=plan.clarification_needed,
            response_type="company_comparison",
            comparison_result=active_comparison_result,
            assets=assets,
            period=period,
            chart_types=chart_types,
            ran_tools=False,
            awaiting_comparison_assets=list(decision.awaiting_comparison_assets),
        )

    tool_names = {t.name for t in plan.tools}

    # 3. Cambio solo de graficos: reutiliza datos, no vuelve a descargar.
    if tool_names == {"render_charts"} and active_comparison_result is not None:
        new_charts = list(plan.chart_types)
        active_comparison_result.chart_types = new_charts
        return ComparisonTurn(
            response="Actualizo la vista con los gráficos solicitados.",
            response_type="company_comparison",
            comparison_result=active_comparison_result,
            assets=assets,
            period=period,
            chart_types=new_charts,
            ran_tools=False,
        )

    # 4. Ejecutar el plan (resolve_assets, compare_assets, render_charts).
    results = execute_plan(plan, on_progress=on_progress)
    compare_res = next((r for r in results if r.tool_name == "compare_assets"), None)
    if compare_res is None or not compare_res.success:
        err = (
            compare_res.error if compare_res else "No se pudo ejecutar la comparación."
        )
        return ComparisonTurn(
            response=f"No pude completar la comparación: {err}",
            response_type="error",
            comparison_result=active_comparison_result,
            assets=assets,
            period=period,
            chart_types=chart_types,
            ran_tools=True,
            is_error=True,
        )

    result: ComparisonResult = compare_res.data
    result.chart_types = list(plan.chart_types)
    tickers_label = join_tickers([a.ticker for a in result.assets])
    response = (
        f"Comparación de {tickers_label} completada "
        f"({result.sessions_count} sesiones comunes, periodo {result.effective_period or result.period})."
    )
    if result.period_adjusted and result.period_warning:
        response += f"\n\n{result.period_warning}"
    if result.warning:
        response += f"\n\nAviso: {result.warning}"

    return ComparisonTurn(
        response=response,
        response_type="company_comparison",
        comparison_result=result,
        assets=[a.ticker for a in result.assets],
        period=result.requested_period or result.period,
        chart_types=list(plan.chart_types),
        ran_tools=True,
    )
