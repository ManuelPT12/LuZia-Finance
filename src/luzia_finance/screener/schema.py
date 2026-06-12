from dataclasses import dataclass, field


@dataclass
class Universe:
    id: str
    name: str
    description: str
    tickers: list[str]
    updated_at: str
    limitation: str


@dataclass
class ScreenerEntry:
    rank: int
    ticker: str
    name: str
    sector: str
    total_return_pct: float | None
    annualized_return_pct: float | None
    annualized_volatility_pct: float | None
    var_95_pct: float | None
    max_drawdown_pct: float | None
    average_volume: float | None
    risk_adjusted_return: float | None
    balanced_score: float | None
    data_source: str
    data_available: bool
    last_date: str | None = None
    limitations: list[str] = field(default_factory=list)


@dataclass
class ScreenerResult:
    universe_id: str
    universe_name: str
    universe_description: str
    universe_updated_at: str
    universe_limitation: str
    requested_period: str
    criterion: str
    top_n: int
    entries: list[ScreenerEntry]
    excluded: list[str]
    generated_at: str
    data_date: str
    limitations: list[str] = field(default_factory=list)
