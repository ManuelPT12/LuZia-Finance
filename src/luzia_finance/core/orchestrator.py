import logging
from collections.abc import Callable
from pathlib import Path

from luzia_finance.analytics.charts import generate_charts
from luzia_finance.analytics.metrics import metrics_from_series, simulate_metrics
from luzia_finance.config import CHARTS_DIR, EMBEDDINGS_DIR
from luzia_finance.core.analysis_result import AnalysisResult
from luzia_finance.core.report import build_report
from luzia_finance.core.resolver import DataStatus, resolve_ticker
from luzia_finance.core.validator import validate_input
from luzia_finance.llm.report_generator import (
    build_provider_from_config,
    generate_narrative,
)
from luzia_finance.market_data.fetcher import MarketDataError, get_prices
from luzia_finance.rag.retriever import retrieve
from luzia_finance.sec_edgar.ingestor import sec_ingest

logger = logging.getLogger(__name__)


class OrchestratorError(Exception):
    pass


def run_analysis(
    ticker: str,
    question: str,
    period: str,
    on_step: Callable[[str], None] | None = None,
) -> AnalysisResult:
    """Ejecuta el analisis completo y devuelve un AnalysisResult estructurado."""

    def _step(msg: str) -> None:
        logger.info(msg)
        if on_step is not None:
            on_step(msg)

    _step("Validando entrada...")
    validation = validate_input(ticker=ticker, question=question, period=period)
    if not validation.ok:
        raise OrchestratorError(validation.error)

    _step("Identificando activo...")
    asset = resolve_ticker(ticker)
    if asset.status == DataStatus.UNKNOWN:
        logger.warning(
            "Ticker %s not found. Report will include limited-data warning.",
            asset.ticker,
        )

    chart_paths: dict[str, Path] = {}
    data_source = "simulados"
    try:
        _step("Obteniendo datos de mercado...")
        series = get_prices(ticker=asset.ticker, period=period)
        data_source = series.source  # "yfinance" o "cache"

        _step("Calculando metricas de riesgo...")
        metrics = metrics_from_series(series)
        logger.info("Using real market data: %d price records", len(series))

        _step("Generando graficos...")
        charts_dir = CHARTS_DIR / f"{asset.ticker}__{period}"
        chart_paths = generate_charts(series, charts_dir)
    except (MarketDataError, ValueError) as exc:
        logger.warning(
            "Market data unavailable (%s). Falling back to simulated metrics.", exc
        )
        _step("Datos de mercado no disponibles. Usando metricas simuladas...")
        metrics = simulate_metrics(ticker=asset.ticker, period=period)
        data_source = "simulados"

    sec_source = "none"
    try:
        sec_source = sec_ingest(ticker=asset.ticker, on_step=_step)
    except Exception as exc:
        logger.warning("sec_ingest error para %s: %s", asset.ticker, exc)
        sec_source = "failed"

    _step("Recuperando evidencias documentales (RAG)...")
    fragments = retrieve(
        query=question,
        index_dir=EMBEDDINGS_DIR,
        empresa=asset.ticker,
        top_k=5,
    )

    llm_narrative = ""
    provider = build_provider_from_config()
    if provider is not None:
        _step("Generando analisis narrativo (LLM)...")
        llm_narrative = generate_narrative(
            asset=asset,
            metrics=metrics,
            fragments=fragments,
            chart_paths=chart_paths,
            question=question,
            period=period,
            provider=provider,
        )

    _step("Construyendo informe...")
    report_path = build_report(
        asset=asset,
        metrics=metrics,
        question=question,
        period=period,
        chart_paths=chart_paths,
        fragments=fragments,
        llm_narrative=llm_narrative,
    )

    logger.info("Analysis complete: %s", report_path)
    return AnalysisResult(
        asset=asset,
        metrics=metrics,
        chart_paths=chart_paths,
        fragments=fragments,
        llm_narrative=llm_narrative,
        report_path=report_path,
        data_source=data_source,
        question=question,
        period=period,
        sec_source=sec_source,
    )


def run(ticker: str, question: str, period: str) -> Path:
    """Interfaz compatible con la CLI. Devuelve solo la ruta del informe."""
    return run_analysis(ticker=ticker, question=question, period=period).report_path
