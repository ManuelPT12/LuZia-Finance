"""Pagina de historial de analisis generados."""

import logging
import re
from datetime import datetime
from pathlib import Path

import streamlit as st

from luzia_finance.config import REPORTS_DIR
from luzia_finance.utils.ui_styles import inject_css, render_hero

inject_css()
logger = logging.getLogger(__name__)

_RUN_ID_RE = re.compile(
    r"^(?P<ticker>[A-Z0-9.]+)__(?P<period>[0-9a-z]+)__(?P<ts>\d{8}T\d{6}Z)$"
)


def _parse_run_id(run_id: str) -> dict | None:
    m = _RUN_ID_RE.match(run_id)
    if not m:
        return None
    ts_raw = m.group("ts")
    try:
        ts = datetime.strptime(ts_raw, "%Y%m%dT%H%M%SZ")
        ts_str = ts.strftime("%Y-%m-%d %H:%M UTC")
    except ValueError:
        ts_str = ts_raw
    return {
        "ticker": m.group("ticker"),
        "period": m.group("period"),
        "timestamp": ts_str,
        "ts_raw": ts_raw,
    }


def _read_question(report_path: Path) -> str:
    """Extrae la pregunta del informe Markdown (linea con 'Pregunta:')."""
    try:
        for line in report_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("**Pregunta:**"):
                return line.replace("**Pregunta:**", "").strip()
    except Exception:
        pass
    return "(pregunta no disponible)"


# ---------------------------------------------------------------------------
# Contenido principal
# ---------------------------------------------------------------------------

render_hero(
    "Mis analisis",
    "Historial de informes generados localmente",
    dark=True,
)

if not REPORTS_DIR.exists():
    st.info(
        "Todavia no se ha generado ningun analisis. Ve a 'Analizar empresa' para empezar."
    )
    st.stop()

runs = sorted(
    [d for d in REPORTS_DIR.iterdir() if d.is_dir()],
    key=lambda d: d.name,
    reverse=True,
)

if not runs:
    st.info(
        "No hay informes guardados. Ve a 'Analizar empresa' para generar el primero."
    )
    st.stop()

st.caption(f"{len(runs)} analisis guardados.")
st.divider()

for run_dir in runs:
    meta = _parse_run_id(run_dir.name)
    if meta is None:
        continue
    report_path = run_dir / "report.md"
    if not report_path.exists():
        continue

    question = _read_question(report_path)
    report_content = report_path.read_text(encoding="utf-8")

    label = f"{meta['ticker']}  —  {meta['period']}  —  {meta['timestamp']}"
    with st.expander(label, expanded=False):
        st.caption(f"Pregunta: {question}")

        col1, col2 = st.columns(2)
        col1.download_button(
            label="Descargar informe (Markdown)",
            data=report_content,
            file_name=f"luzia_{meta['ticker']}_{meta['period']}_{meta['ts_raw']}.md",
            mime="text/markdown",
            key=f"dl_{run_dir.name}",
            use_container_width=True,
        )

        if col2.button(
            "Ver informe", key=f"view_{run_dir.name}", use_container_width=True
        ):
            st.markdown(report_content)

st.divider()
st.caption(
    "Los informes se almacenan localmente en outputs/reports/. "
    "No se comparten ni se envian a servicios externos."
)
