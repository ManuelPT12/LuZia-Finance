"""Schemas Pydantic para el pipeline agentico de LuzIA Finance."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Annotated, Any, Literal, get_args

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Tipos enumerados
# ---------------------------------------------------------------------------

PlanIntent = Literal[
    "educational",
    "company_analysis",
    "company_comparison",
    "news",
    "market_overview",
    "active_report",
    "current_price",
    "screener",
    "guardrail",
    "out_of_scope",
    # Intenciones conversacionales de respuesta minima
    "chart_request",
    "risk_question",
    "compare_risks",
]


class ResponseScope(str, Enum):
    """Profundidad de respuesta solicitada.

    Separa la intencion (que activo/operacion) de la profundidad (cuanto mostrar).
    La regla es ejecutar la minima profundidad necesaria para responder; nunca usar
    `full_analysis` como opcion por defecto.
    """

    answer_only = "answer_only"
    chart_only = "chart_only"
    metrics_only = "metrics_only"
    risks_only = "risks_only"
    news_only = "news_only"
    comparison_summary = "comparison_summary"
    overview_compact = "overview_compact"
    full_analysis = "full_analysis"
    full_report = "full_report"


ChartType = Literal[
    "price_line",
    "price_bar",
    "returns",
    "drawdown",
    "rolling_volatility",
    "volume",
    "normalized_price",
    "cumulative_return",
    "bar_metrics",
    "drawdown_comparison",
    "rolling_volatility_comparison",
]

ProgressStatus = Literal["pending", "running", "success", "warning", "error"]

ToolName = Literal[
    "resolve_assets",
    "get_current_price",
    "analyze_asset",
    "compare_assets",
    "render_charts",
    "get_recent_news",
    "interpret_news",
    "build_market_overview",
    "get_sec_evidence",
    "screen_assets",
]

ScreenerCriterion = Literal[
    "historical_return",
    "lowest_volatility",
    "lowest_drawdown",
    "highest_risk_adjusted_return",
    "highest_volume",
    "balanced_score",
]

# Conjuntos inmutables para validacion en tiempo de ejecucion
REGISTERED_TOOLS: frozenset[str] = frozenset(get_args(ToolName))
VALID_CHART_TYPES: frozenset[str] = frozenset(get_args(ChartType))
VALID_INTENTS: frozenset[str] = frozenset(get_args(PlanIntent))


def _utc_now() -> str:
    return datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------------------
# ToolCall
# ---------------------------------------------------------------------------


class ToolCall(BaseModel):
    name: ToolName
    args: dict[str, Any] = Field(default_factory=dict)
    critical: bool = True


# ---------------------------------------------------------------------------
# ToolResult
# ---------------------------------------------------------------------------


class ToolResult(BaseModel):
    tool_name: ToolName
    success: bool
    data: Any = None
    error: str | None = None
    source: str = ""
    fetched_at: str = Field(default_factory=_utc_now)


# ---------------------------------------------------------------------------
# ProgressEvent
# ---------------------------------------------------------------------------


class ProgressEvent(BaseModel):
    stage: str
    message: str
    status: ProgressStatus = "running"
    tool_name: str = ""
    timestamp: str = Field(default_factory=_utc_now)


# ---------------------------------------------------------------------------
# Plan
# ---------------------------------------------------------------------------


class Plan(BaseModel):
    intent: PlanIntent
    assets: list[str] = Field(default_factory=list)
    period: str | None = None
    tools: list[ToolCall] = Field(default_factory=list)
    chart_types: list[ChartType] = Field(default_factory=list)
    requires_news: bool = False
    requires_rag: bool = False
    requires_screener: bool = False
    universe: str | None = None
    criterion: ScreenerCriterion | None = None
    top_n: Annotated[int, Field(ge=1, le=10)] = 5
    context_update: bool = False
    clarification_needed: str | None = None
    response_scope: ResponseScope = ResponseScope.full_analysis


# ---------------------------------------------------------------------------
# ReviewerResult
# ---------------------------------------------------------------------------


class ReviewerResult(BaseModel):
    approved: bool
    issues: list[str] = Field(default_factory=list)
    missing_disclaimers: list[str] = Field(default_factory=list)
    unsupported_claims: list[str] = Field(default_factory=list)
    forbidden_advice: list[str] = Field(default_factory=list)
    source_mismatches: list[str] = Field(default_factory=list)
    corrected_answer: str = ""
