"""Tests del flujo de grafico unico (chart_only) sin red."""

from luzia_finance.agents.conversation_core import (
    is_chart_request,
    normalize_typos,
)
from luzia_finance.llm.intent_router import extract_chart_types
from luzia_finance.market_data.schema import PriceRecord, PriceSeries
from luzia_finance.ui import chart_flow


def _fake_series(ticker="TSLA"):
    records = [
        PriceRecord(
            date=f"2024-01-{i:02d}",
            open=100 + i,
            high=101 + i,
            low=99 + i,
            close=100 + i,
            volume=1000 + i,
        )
        for i in range(1, 21)
    ]
    return PriceSeries(
        ticker=ticker,
        period="1y",
        interval="1d",
        fetched_at="2024-01-21T00:00:00Z",
        source="cache",
        records=records,
    )


class TestChartRequestDetection:
    def test_grafica_de_barras_is_chart_request(self):
        assert is_chart_request(
            "quiero una gráfica de barras de cómo ha ido este último año Tesla"
        )

    def test_explicit_analysis_is_not_chart_request(self):
        assert not is_chart_request("analiza Tesla en profundidad con gráficos")

    def test_informe_is_not_chart_request(self):
        assert not is_chart_request("genera un informe completo de Tesla")


class TestProcessChartOnly:
    def test_returns_figure_and_compact_text(self, monkeypatch):
        monkeypatch.setattr(
            chart_flow, "get_prices", lambda ticker, period: _fake_series(ticker)
        )
        turn = chart_flow.process_chart_only_turn("TSLA", "1y", ["price_bar"])
        assert not turn.is_error
        assert turn.figure is not None
        assert "Tesla" not in turn.response or "TSLA" in turn.response
        # Respuesta minima: no menciona informe ni evidencias RAG ni ZIP.
        low = turn.response.lower()
        assert "informe" not in low
        assert "evidencias rag" not in low
        assert "zip" not in low

    def test_period_label_accented(self, monkeypatch):
        monkeypatch.setattr(
            chart_flow, "get_prices", lambda ticker, period: _fake_series(ticker)
        )
        turn = chart_flow.process_chart_only_turn("TSLA", "1y", ["price_line"])
        assert "1 año" in turn.response

    def test_drawdown_chart_type_detected(self, monkeypatch):
        monkeypatch.setattr(
            chart_flow, "get_prices", lambda ticker, period: _fake_series(ticker)
        )
        turn = chart_flow.process_chart_only_turn("TSLA", "1y", ["drawdown"])
        assert not turn.is_error
        assert turn.figure is not None

    def test_empty_series_is_error(self, monkeypatch):
        empty = PriceSeries(
            ticker="TSLA",
            period="1y",
            interval="1d",
            fetched_at="x",
            source="cache",
            records=[],
        )
        monkeypatch.setattr(chart_flow, "get_prices", lambda ticker, period: empty)
        turn = chart_flow.process_chart_only_turn("TSLA", "1y", ["price_line"])
        assert turn.is_error


class TestTypoNormalizationForCharts:
    def test_drowndown_normalizes_to_drawdown(self):
        norm = normalize_typos("como ha ido su drowndown")
        assert "drawdown" in norm

    def test_drowndown_chart_type_extracted_after_normalize(self):
        msg = normalize_typos("como ha ido su drowndown")
        charts = extract_chart_types(msg)
        assert "drawdown" in charts

    def test_drawdon_normalizes(self):
        norm = normalize_typos("graficame el drawdon")
        assert "drawdown" in norm

    def test_correct_drawdown_passes_through(self):
        charts = extract_chart_types("cómo ha ido su drawdown")
        assert "drawdown" in charts
