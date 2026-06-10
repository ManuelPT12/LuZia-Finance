import logging
import re
from datetime import datetime, timedelta, timezone

from luzia_finance.market_data import cache as _cache
from luzia_finance.market_data.schema import PriceRecord, PriceSeries

logger = logging.getLogger(__name__)

DEFAULT_INTERVAL = "1d"

# Periodos que yfinance acepta como string nativo
_YF_NATIVE: dict[str, str] = {
    "1m": "1mo",
    "3m": "3mo",
    "6m": "6mo",
    "1y": "1y",
    "2y": "2y",
    "5y": "5y",
    "10y": "10y",
    "max": "max",
}

_PERIOD_CODE_RE = re.compile(r"^(\d+)([my])$")


class MarketDataError(Exception):
    pass


def _period_to_yf_kwargs(period: str, interval: str) -> dict:
    """Convierte nuestro codigo de periodo a kwargs para yfinance history()."""
    yf_period = _YF_NATIVE.get(period)
    if yf_period:
        return {"period": yf_period, "interval": interval}

    m = _PERIOD_CODE_RE.match(period)
    if not m:
        raise MarketDataError(
            f"Periodo no reconocido: {period!r}. "
            "Formato esperado: numero + 'm'/'y' o 'max'."
        )

    n, unit = int(m.group(1)), m.group(2)
    end = datetime.now(tz=timezone.utc)

    if unit == "y":
        try:
            start = end.replace(year=end.year - n)
        except ValueError:
            start = end.replace(year=end.year - n, month=2, day=28)
    else:
        start = end - timedelta(days=n * 30)

    return {
        "start": start.strftime("%Y-%m-%d"),
        "end": end.strftime("%Y-%m-%d"),
        "interval": interval,
    }


def _fetch_from_yfinance(ticker: str, period: str, interval: str) -> PriceSeries:
    try:
        import yfinance as yf
    except ImportError as exc:
        raise MarketDataError(
            "yfinance no esta instalado. Ejecuta: pip install yfinance"
        ) from exc

    kwargs = _period_to_yf_kwargs(period, interval)
    logger.info(
        "Fetching from yfinance: ticker=%s period=%s kwargs=%s",
        ticker,
        period,
        {k: v for k, v in kwargs.items() if k != "interval"},
    )
    df = yf.Ticker(ticker).history(**kwargs)

    if df.empty:
        raise MarketDataError(
            f"yfinance no devolvio datos para ticker={ticker!r} period={period!r}. "
            "Verifica que el ticker existe y tiene datos en el periodo solicitado."
        )

    records = [
        PriceRecord(
            date=ts.strftime("%Y-%m-%d"),
            open=round(float(row.get("Open", 0.0)), 4),
            high=round(float(row.get("High", 0.0)), 4),
            low=round(float(row.get("Low", 0.0)), 4),
            close=round(float(row.get("Close", 0.0)), 4),
            volume=int(row.get("Volume", 0)),
        )
        for ts, row in df.iterrows()
    ]

    return PriceSeries(
        ticker=ticker,
        period=period,
        interval=interval,
        fetched_at=datetime.now(timezone.utc).isoformat(),
        source="yfinance",
        records=records,
    )


def get_prices(
    ticker: str,
    period: str = "1y",
    interval: str = DEFAULT_INTERVAL,
    force_refresh: bool = False,
) -> PriceSeries:
    if not force_refresh:
        cached = _cache.load(ticker, period, interval)
        if cached is not None:
            return cached

    series = _fetch_from_yfinance(ticker, period, interval)
    _cache.save(series)
    return series
