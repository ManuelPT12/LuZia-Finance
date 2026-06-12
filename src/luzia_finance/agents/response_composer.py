"""ResponseComposer: compone el texto del chat a partir de resultados estructurados.

No llama al LLM ni inventa datos: solo formatea hechos ya calculados o sintesis ya
validadas. Mantiene separados hechos, interpretacion y limitaciones.
"""

from __future__ import annotations

from luzia_finance.news.context_builder import NewsItem
from luzia_finance.overview.schema import OverviewResult

_NO_REALTIME = "último cierre disponible"


def compose_news_list(news_items: list[NewsItem]) -> str:
    """Lista estructurada de noticias con ids citables."""
    if not news_items:
        return "No se han recuperado noticias recientes para este activo."
    lines: list[str] = []
    for item in news_items:
        meta = " - ".join(p for p in (item.publisher, item.published_at) if p)
        head = f"**[{item.id}]** {item.title}"
        if meta:
            head += f"  \n_{meta}_"
        if item.url:
            head += f"  \n[Enlace]({item.url})"
        if item.summary:
            head += f"  \n{item.summary}"
        lines.append(head)
    return "\n\n".join(lines)


def compose_overview_response(result: OverviewResult) -> str:
    """Resumen breve del overview para el chat (el detalle va en el panel)."""
    parts: list[str] = []
    name = result.company_name or result.ticker
    if result.last_price is not None:
        change = ""
        if result.recent_change_pct is not None:
            sign = "+" if result.recent_change_pct >= 0 else ""
            pct = result.recent_change_pct
            change = f" ({sign}{pct:.2f}% en {result.period})"
        nota = ""
        if result.price_type == _NO_REALTIME:
            nota = " — último cierre disponible, no cotización intradía"
        parts.append(
            f"**{name} ({result.ticker})**: {result.last_price:.2f}{change}{nota}."
        )
    else:
        parts.append(f"**{name} ({result.ticker})**: sin precio reciente disponible.")

    if result.llm_available and result.llm_summary:
        parts.append(result.llm_summary)
    elif result.news_items:
        parts.append(
            "Interpretacion automatica no disponible. Noticias recuperadas mas abajo."
        )

    parts.append("El detalle, el gráfico y las noticias aparecen en el panel inferior.")
    return "\n\n".join(parts)
