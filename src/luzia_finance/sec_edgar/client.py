"""Cliente HTTP para SEC EDGAR con rate limiting y reintentos."""

import logging
import time
from threading import Lock

import requests

from luzia_finance.config import SEC_RATE_LIMIT, SEC_TIMEOUT, SEC_USER_AGENT

logger = logging.getLogger(__name__)


class SECClientError(Exception):
    pass


class _TokenBucket:
    def __init__(self, rate: float) -> None:
        self._rate = rate
        self._tokens = rate
        self._last = time.monotonic()
        self._lock = Lock()

    def acquire(self) -> None:
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last
            self._tokens = min(self._rate, self._tokens + elapsed * self._rate)
            self._last = now
            if self._tokens < 1.0:
                sleep_time = (1.0 - self._tokens) / self._rate
                time.sleep(sleep_time)
                self._tokens = 0.0
            else:
                self._tokens -= 1.0


_bucket = _TokenBucket(rate=SEC_RATE_LIMIT)


def get(url: str, retries: int = 3) -> requests.Response:
    """GET con rate limiting y reintentos exponenciales."""
    headers = {
        "User-Agent": SEC_USER_AGENT,
        "Accept-Encoding": "gzip, deflate",
    }
    delay = 2.0
    last_exc: Exception | None = None

    for attempt in range(retries):
        _bucket.acquire()
        try:
            resp = requests.get(url, headers=headers, timeout=SEC_TIMEOUT)
            if resp.status_code == 429:
                logger.warning("SEC EDGAR rate limit (429). Espera %ss.", delay)
                time.sleep(delay)
                delay *= 2
                continue
            resp.raise_for_status()
            return resp
        except requests.RequestException as exc:
            last_exc = exc
            if attempt < retries - 1:
                logger.warning(
                    "SEC EDGAR error (intento %d/%d): %s. Reintentando.",
                    attempt + 1,
                    retries,
                    exc,
                )
                time.sleep(delay)
                delay *= 2

    raise SECClientError(f"SEC EDGAR no disponible tras {retries} intentos: {last_exc}")
