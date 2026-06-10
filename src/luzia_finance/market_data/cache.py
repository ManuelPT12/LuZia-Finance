import json
import logging
from pathlib import Path

from luzia_finance.config import CACHE_DIR
from luzia_finance.market_data.schema import PriceRecord, PriceSeries

logger = logging.getLogger(__name__)

_PRICES_CACHE_DIR: Path = CACHE_DIR / "prices"


def _cache_path(ticker: str, period: str, interval: str) -> Path:
    key = f"{ticker}__{period}__{interval}"
    return _PRICES_CACHE_DIR / f"{key}.json"


def load(ticker: str, period: str, interval: str) -> PriceSeries | None:
    path = _cache_path(ticker, period, interval)
    if not path.exists():
        logger.debug("Cache miss: %s", path.name)
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        series = PriceSeries(
            ticker=data["ticker"],
            period=data["period"],
            interval=data["interval"],
            fetched_at=data["fetched_at"],
            source="cache",
            records=[PriceRecord(**r) for r in data["records"]],
        )
        logger.info("Cache hit: %s (%d records)", path.name, len(series))
        return series
    except Exception as exc:
        logger.warning("Cache read failed for %s: %s — will re-fetch", path.name, exc)
        return None


def save(series: PriceSeries) -> None:
    _PRICES_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = _cache_path(series.ticker, series.period, series.interval)
    payload = {
        "ticker": series.ticker,
        "period": series.period,
        "interval": series.interval,
        "fetched_at": series.fetched_at,
        "records": [
            {
                "date": r.date,
                "open": r.open,
                "high": r.high,
                "low": r.low,
                "close": r.close,
                "volume": r.volume,
            }
            for r in series.records
        ],
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    logger.info("Cache saved: %s (%d records)", path.name, len(series))
