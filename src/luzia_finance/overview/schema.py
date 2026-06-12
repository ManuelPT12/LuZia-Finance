from dataclasses import dataclass, field

from luzia_finance.market_data.schema import PriceSeries
from luzia_finance.news.context_builder import NewsItem


@dataclass
class OverviewResult:
    ticker: str
    company_name: str
    last_price: float | None
    price_date: str
    price_type: str  # "último cierre disponible" | "caché local" | "datos simulados"
    recent_change_pct: float | None
    period: str
    price_series: PriceSeries | None
    news_items: list[NewsItem]
    llm_summary: str
    limitations: list[str] = field(default_factory=list)
    data_source: str = "yfinance"
    generated_at: str = ""
    llm_available: bool = False
