"""Panel de resultados de analisis individual.

Renderiza AnalysisResult completo: header, metricas, graficos Plotly,
informe, evidencias RAG, noticias y descarga.
Sin logica financiera: solo composicion Streamlit.
"""

import logging
from pathlib import Path

import streamlit as st

from luzia_finance.core.analysis_result import AnalysisResult
from luzia_finance.ui.common import data_source_badge, period_label, show_alert
from luzia_finance.utils.ui_styles import _risk_label, render_company_card

logger = logging.getLogger(__name__)

_ROLLING_VOL_WINDOW = 30


def _fetch_series(result: AnalysisResult):
    """Obtiene PriceSeries desde cache para graficos Plotly. None si falla."""
    try:
        from luzia_finance.market_data.fetcher import get_prices

        return get_prices(ticker=result.asset.ticker, period=result.period)
    except Exception as exc:
        logger.warning(
            "No se pudo obtener serie Plotly para %s: %s", result.asset.ticker, exc
        )
        return None


def render_header(result: AnalysisResult) -> None:
    """Tarjeta de activo + badges de fuente de datos."""
    confidence_map = {"full": "Medio", "limited": "Bajo", "unknown": "Bajo"}
    confidence = confidence_map.get(result.asset.status.value, "Bajo")
    render_company_card(
        ticker=result.asset.ticker,
        name=result.asset.name,
        sector=result.asset.sector,
        period=period_label(result.period),
        confidence=confidence,
    )
    st.caption(f"Pregunta: {result.question}")
    label, severity = data_source_badge(result.data_source)
    show_alert(f"Origen de datos: {label}", severity)
    sec_src = getattr(result, "sec_source", "none")
    if sec_src == "official":
        st.success("Documentación SEC EDGAR: 10-K oficial indexado y disponible.")
    elif sec_src == "cached":
        st.info("Documentación SEC EDGAR: 10-K oficial reutilizado desde caché.")
    elif sec_src == "failed":
        st.warning("SEC EDGAR no disponible. Usando corpus documental de fallback.")


def render_metrics(result: AnalysisResult) -> None:
    """5 metricas de riesgo en columnas con color-coding."""
    m = result.metrics
    tag = " (sim.)" if m.simulated else ""
    risk_lbl, risk_dc = _risk_label(m.volatility_annualized)
    ret = m.mean_return_annualized
    cols = st.columns(5)
    cols[0].metric(
        f"Volatilidad anualizada{tag}",
        f"{m.volatility_annualized:.2%}",
        delta=risk_lbl,
        delta_color=risk_dc,
    )
    cols[1].metric(f"VaR hist. 95 %{tag}", f"{m.var_95_hist:.2%}")
    cols[2].metric(f"Drawdown máximo{tag}", f"{m.max_drawdown:.2%}")
    cols[3].metric(
        f"Retorno med. anualizado{tag}",
        f"{ret:.2%}",
        delta="Positivo" if ret >= 0 else "Negativo",
        delta_color="normal" if ret >= 0 else "inverse",
    )
    cols[4].metric("Días analizados", str(m.n_periods))
    if m.simulated:
        st.caption(f"Nota: {m.note}")


def _fallback_png(result: AnalysisResult, key: str) -> None:
    path = result.chart_paths.get(key)
    if path and Path(path).exists():
        st.image(str(path), use_container_width=True)
    else:
        st.info("Grafico no disponible.")


def render_charts(result: AnalysisResult) -> None:
    """5 graficos Plotly interactivos con fallback a PNG si la serie falla."""
    from luzia_finance.visualization.plotly_charts import (
        drawdown_chart,
        price_chart,
        returns_chart,
        rolling_volatility_chart,
        volume_chart,
    )

    series = _fetch_series(result)
    has_series = series is not None and not series.is_empty()

    tab_pr, tab_ret, tab_dd, tab_vol, tab_vl = st.tabs(
        ["Precio", "Retornos", "Drawdown", "Volatilidad movil", "Volumen"]
    )

    with tab_pr:
        if has_series:
            fig = price_chart(series)
            if fig:
                st.plotly_chart(fig, use_container_width=True)
            else:
                _fallback_png(result, "price")
        else:
            _fallback_png(result, "price")

    with tab_ret:
        if has_series:
            fig = returns_chart(series)
            if fig:
                st.plotly_chart(fig, use_container_width=True)
            else:
                _fallback_png(result, "returns")
        else:
            _fallback_png(result, "returns")

    with tab_dd:
        if has_series:
            fig = drawdown_chart(series)
            if fig:
                st.plotly_chart(fig, use_container_width=True)
            else:
                _fallback_png(result, "drawdown")
        else:
            _fallback_png(result, "drawdown")

    with tab_vol:
        if has_series:
            fig = rolling_volatility_chart(series, window=_ROLLING_VOL_WINDOW)
            if fig:
                st.caption(
                    f"Volatilidad movil anualizada — ventana de {_ROLLING_VOL_WINDOW} sesiones."
                )
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info(
                    f"Se necesitan al menos {_ROLLING_VOL_WINDOW + 2} sesiones "
                    "para calcular la volatilidad movil."
                )
        else:
            st.info("Serie de precios no disponible.")

    with tab_vl:
        if has_series:
            fig = volume_chart(series)
            if fig:
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("Datos de volumen no disponibles para este activo o periodo.")
        else:
            st.info("Serie de precios no disponible.")


def render_report(result: AnalysisResult) -> None:
    if result.report_path.exists():
        st.markdown(result.report_path.read_text(encoding="utf-8"))
    else:
        st.warning("El informe no pudo cargarse.")


def render_fragments(result: AnalysisResult) -> None:
    if not result.fragments:
        st.info(
            "No se recuperaron evidencias documentales para este activo. "
            "El RAG local cubre: AAPL, MSFT, GOOGL y TSLA (corpus sintetico academico)."
        )
        return

    official_count = sum(1 for f in result.fragments if f.es_oficial)
    synthetic_count = len(result.fragments) - official_count

    if official_count > 0:
        st.success(
            f"Fuente oficial SEC EDGAR: {official_count} "
            f"fragmento{'s' if official_count != 1 else ''}"
        )
    if synthetic_count > 0:
        st.info(
            f"Corpus sintetico de validacion: {synthetic_count} "
            f"fragmento{'s' if synthetic_count != 1 else ''}"
        )

    for i, frag in enumerate(result.fragments, 1):
        badge = "[OFICIAL]" if frag.es_oficial else "[SINTETICO]"
        with st.expander(
            f"[{i}] {badge} {frag.fuente}  —  Relevancia: {frag.score:.2f}",
            expanded=False,
        ):
            c1, c2, c3 = st.columns(3)
            c1.caption(f"Empresa: {frag.empresa}")
            c2.caption(f"Fecha: {frag.fecha}")
            c3.caption(f"Tipo: {frag.tipo_documento}")
            if frag.es_oficial and frag.section:
                st.caption(f"Seccion: {frag.section}")
            if frag.es_oficial and frag.url_origen:
                st.caption(f"Fuente SEC: {frag.url_origen}")
            preview = frag.content[:600] + ("..." if len(frag.content) > 600 else "")
            st.markdown(f"> {preview}")


def render_news(ticker: str) -> None:
    """Lista de noticias recientes desde yfinance."""
    from luzia_finance.news.fetcher import get_news

    try:
        articles = get_news(ticker=ticker, max_items=5)
    except Exception as exc:
        logger.warning("Error fetching news for %s: %s", ticker, exc)
        articles = []

    if not articles:
        st.info(
            f"No hay noticias disponibles para {ticker}. "
            "yfinance puede no devolver noticias para todos los tickers."
        )
        return

    st.caption(
        "Noticias externas (yfinance / Yahoo Finance). "
        "No son evidencias RAG verificadas. No constituyen base para decisiones de inversion."
    )
    for article in articles:
        with st.container(border=True):
            title_display = article.title or "(Sin titulo)"
            if article.link:
                st.markdown(f"**[{title_display}]({article.link})**")
            else:
                st.markdown(f"**{title_display}**")
            meta = " | ".join(p for p in [article.publisher, article.published_at] if p)
            if meta:
                st.caption(meta)
            if article.summary:
                st.markdown(article.summary[:280])


def render_download(result: AnalysisResult) -> None:
    import io
    import zipfile

    col1, col2 = st.columns(2)
    if result.report_path.exists():
        col1.download_button(
            label="Descargar informe (Markdown)",
            data=result.report_path.read_text(encoding="utf-8"),
            file_name=f"luzia_{result.asset.ticker}_{result.period}.md",
            mime="text/markdown",
            use_container_width=True,
        )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        if result.report_path.exists():
            zf.write(result.report_path, "report.md")
        for _name, path in result.chart_paths.items():
            if isinstance(path, Path) and path.exists():
                zf.write(path, f"charts/{path.name}")
    buf.seek(0)
    col2.download_button(
        label="Descargar paquete (ZIP)",
        data=buf.read(),
        file_name=f"luzia_{result.asset.ticker}_{result.period}.zip",
        mime="application/zip",
        use_container_width=True,
    )


def render_limitations() -> None:
    with st.expander("Limitaciones del análisis", expanded=False):
        st.info(
            "- Datos de mercado: yfinance / Yahoo Finance. No auditados para uso profesional.\n"
            "- Métricas históricas: no predicen comportamiento futuro.\n"
            "- Documentos RAG: sintéticos y no oficiales, creados para el TFM.\n"
            "- Sin asesoramiento financiero: no recomienda comprar, vender ni mantener.\n"
            "- Uso académico: prototipo de investigación universitaria (TFM)."
        )


def render_analysis(result: AnalysisResult) -> None:
    """Panel completo: header + metricas + tabs (Graficos | Informe | Evidencias | Noticias | Descargar)."""
    render_header(result)
    st.divider()
    render_metrics(result)
    st.divider()

    tab_charts, tab_report, tab_docs, tab_news, tab_dl = st.tabs(
        ["Gráficos", "Informe", "Evidencias RAG", "Noticias recientes", "Descargar"]
    )
    with tab_charts:
        render_charts(result)
    with tab_report:
        render_report(result)
    with tab_docs:
        st.caption(
            "Fragmentos del corpus documental local (RAG). "
            "Documentos sinteticos para validacion academica del TFM."
        )
        render_fragments(result)
    with tab_news:
        render_news(result.asset.ticker)
    with tab_dl:
        render_download(result)

    render_limitations()
