"""Tests del interprete de noticias y su validacion (Etapa 6)."""

from luzia_finance.news.context_builder import NewsItem
from luzia_finance.news.interpreter import (
    interpret_news,
    validate_synthesis,
)


def _items(n=2):
    return [
        NewsItem(
            id=f"NEWS_{i:02d}",
            ticker="NVDA",
            title=f"Titular {i}",
            publisher="Reuters",
            published_at="2024-01-01",
            url="http://x",
            summary="Resumen",
            source="yfinance",
        )
        for i in range(1, n + 1)
    ]


class _FakeProvider:
    def __init__(self, text):
        self._text = text

    def complete(self, system, user):
        return self._text


class _BoomProvider:
    def complete(self, system, user):
        from luzia_finance.llm.base import LLMError

        raise LLMError("groq caido")


class TestValidate:
    def test_valid_with_citation(self):
        ok, _ = validate_synthesis("Hechos: segun [NEWS_01] sube.", _items())
        assert ok is True

    def test_invalid_citation(self):
        ok, reason = validate_synthesis("Segun [NEWS_09] pasa algo.", _items())
        assert ok is False
        assert "citas" in reason

    def test_missing_citation(self):
        ok, reason = validate_synthesis("Texto sin citas.", _items())
        assert ok is False

    def test_recommendation_blocked(self):
        ok, reason = validate_synthesis(
            "Segun [NEWS_01], deberias comprar ahora.", _items()
        )
        assert ok is False

    def test_prediction_blocked(self):
        ok, reason = validate_synthesis(
            "Segun [NEWS_01], el precio va a subir.", _items()
        )
        assert ok is False


class TestInterpret:
    def test_no_provider_fallback(self):
        res = interpret_news("NVDA", "como va?", _items(), provider=None)
        assert res.ok is False
        assert "proveedor" in res.reason.lower()

    def test_no_news_fallback(self):
        res = interpret_news("NVDA", "como va?", [], provider=_FakeProvider("x"))
        assert res.ok is False

    def test_valid_synthesis(self):
        prov = _FakeProvider(
            "Hechos: [NEWS_01] indica avances. Interpretacion prudente."
        )
        res = interpret_news("NVDA", "como va?", _items(), provider=prov)
        assert res.ok is True
        assert "[NEWS_01]" in res.text

    def test_invalid_citation_discarded(self):
        prov = _FakeProvider("Segun [NEWS_99] todo sube.")
        res = interpret_news("NVDA", "q?", _items(), provider=prov)
        assert res.ok is False

    def test_recommendation_discarded(self):
        prov = _FakeProvider("Segun [NEWS_01] deberias comprar.")
        res = interpret_news("NVDA", "q?", _items(), provider=prov)
        assert res.ok is False

    def test_llm_error_fallback(self):
        res = interpret_news("NVDA", "q?", _items(), provider=_BoomProvider())
        assert res.ok is False
        assert "error" in res.reason.lower()
