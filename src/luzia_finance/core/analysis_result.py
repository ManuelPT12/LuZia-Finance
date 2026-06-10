from dataclasses import dataclass
from pathlib import Path

from luzia_finance.analytics.metrics import RiskMetrics
from luzia_finance.core.resolver import AssetInfo
from luzia_finance.rag.schema import RetrievedFragment


@dataclass
class AnalysisResult:
    asset: AssetInfo
    metrics: RiskMetrics
    chart_paths: dict[str, Path]
    fragments: list[RetrievedFragment]
    llm_narrative: str
    report_path: Path
    data_source: str  # "yfinance" | "cache" | "simulados"
    question: str
    period: str
    sec_source: str = "none"  # "official" | "cached" | "skipped" | "failed" | "none"

    def data_source_label(self) -> str:
        if self.data_source == "yfinance":
            return "Datos en tiempo real (yfinance / Yahoo Finance)"
        if self.data_source == "cache":
            return "Datos cacheados localmente (yfinance / Yahoo Finance)"
        return "Datos simulados (activo no reconocido)"
