from dataclasses import dataclass, field


@dataclass
class AssetComparison:
    ticker: str
    name: str
    dates: list[str]
    closes_base100: list[float]
    total_return_pct: float
    annualized_volatility_pct: float
    max_drawdown_pct: float
    annualized_return_pct: float = 0.0
    var_95_daily_pct: float = 0.0


@dataclass
class ComparisonResult:
    assets: list[AssetComparison]
    period: str
    sessions_count: int
    warning: str | None
    generated_at: str
    # Periodo solicitado por el usuario frente al efectivamente disponible.
    requested_period: str = ""
    effective_period: str = ""
    common_start_date: str = ""
    common_end_date: str = ""
    available_sessions: int = 0
    period_adjusted: bool = False
    period_warning: str | None = None
    data_source: str = "yfinance"
    chart_types: list[str] = field(default_factory=list)
    skipped_tickers: list[str] = field(default_factory=list)
