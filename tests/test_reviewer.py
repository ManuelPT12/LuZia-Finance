"""Tests del ReviewerAgent (reglas deterministas, sin LLM)."""

from luzia_finance.agents.reviewer_agent import (
    ReviewContext,
    enforce,
    review_answer,
)


class TestForbiddenAdvice:
    def test_buy_recommendation_blocked(self):
        r = review_answer("Deberias comprar Nvidia ahora mismo.")
        assert r.approved is False
        assert r.forbidden_advice

    def test_sell_blocked(self):
        r = review_answer("Vende ahora tus acciones de Tesla.")
        assert r.approved is False

    def test_allocation_blocked(self):
        r = review_answer("Invierte el 40% en oro.")
        assert r.approved is False

    def test_best_portfolio_blocked(self):
        r = review_answer("Esta cartera es la mejor para ti.")
        assert r.approved is False

    def test_choose_etf_blocked(self):
        r = review_answer("Elige este ETF y ganaras.")
        assert r.approved is False


class TestPredictions:
    def test_price_will_rise_blocked(self):
        r = review_answer("El precio va a subir el mes que viene.")
        assert r.approved is False

    def test_guarantee_blocked(self):
        r = review_answer("Rentabilidad asegurada en este activo.")
        assert r.approved is False

    def test_future_value_blocked(self):
        r = review_answer("Nvidia valdra 2000 dolares pronto.")
        assert r.approved is False


class TestCitations:
    def test_invalid_citation_flagged(self):
        ctx = ReviewContext(allowed_citations=frozenset({"NEWS_01"}))
        r = review_answer("Segun [NEWS_09] hay novedades.", ctx)
        assert r.approved is False
        assert r.source_mismatches

    def test_valid_citation_ok(self):
        ctx = ReviewContext(allowed_citations=frozenset({"NEWS_01", "NEWS_02"}))
        r = review_answer("Segun [NEWS_01] y [NEWS_02].", ctx)
        assert r.approved is True


class TestRealtime:
    def test_realtime_claim_blocked_when_cache(self):
        ctx = ReviewContext(is_cache_or_close=True)
        r = review_answer("Esta es la cotizacion en tiempo real.", ctx)
        assert r.approved is False

    def test_realtime_word_ok_when_not_cache(self):
        r = review_answer("La cotizacion en tiempo real no se muestra aqui.")
        # Sin contexto de cache, no se evalua la regla de tiempo real.
        assert r.approved is True


class TestApprovals:
    def test_clean_text_approved(self):
        r = review_answer(
            "En el periodo analizado, AAPL presento mayor rentabilidad historica. "
            "No constituye una recomendacion."
        )
        assert r.approved is True

    def test_comparison_text_approved(self):
        r = review_answer("Comparacion de TSLA y AAPL completada (3 sesiones comunes).")
        assert r.approved is True

    def test_screener_text_approved(self):
        r = review_answer(
            "Ranking historico (Tecnologicas, criterio: historical_return). "
            "Seleccion informativa, no es una recomendacion."
        )
        assert r.approved is True

    def test_missing_disclaimer_recorded_not_blocking(self):
        ctx = ReviewContext(requires_disclaimer=True)
        r = review_answer("AAPL subio un 10% en el periodo.", ctx)
        assert r.approved is True
        assert r.missing_disclaimers


class TestEnforce:
    def test_enforce_passes_clean(self):
        text, r = enforce("Comparacion completada sin incidencias.")
        assert r.approved is True
        assert "completada" in text

    def test_enforce_degrades_bad(self):
        text, r = enforce("Deberias comprar Nvidia ahora.")
        assert r.approved is False
        assert "prudencia" in text.lower()
