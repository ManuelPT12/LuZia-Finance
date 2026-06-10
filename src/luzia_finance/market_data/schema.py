from dataclasses import dataclass, field


@dataclass
class PriceRecord:
    date: str  # ISO 8601: YYYY-MM-DD
    open: float
    high: float
    low: float
    close: float
    volume: int


@dataclass
class PriceSeries:
    ticker: str
    period: str
    interval: str
    fetched_at: str  # ISO 8601 datetime
    source: str  # "yfinance" | "cache"
    records: list[PriceRecord] = field(default_factory=list)

    def __len__(self) -> int:
        return len(self.records)

    def is_empty(self) -> bool:
        return len(self.records) == 0

    def closes(self) -> list[float]:
        return [r.close for r in self.records]

    def dates(self) -> list[str]:
        return [r.date for r in self.records]
