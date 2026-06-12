"""Utilidades de UI compartidas entre paginas. Sin logica financiera."""

import re

import streamlit as st

_PERIOD_LABELS: dict[str, str] = {
    "1m": "1 mes",
    "3m": "3 meses",
    "6m": "6 meses",
    "1y": "1 año",
    "2y": "2 años",
    "3y": "3 años",
    "5y": "5 años",
    "10y": "10 años",
    "max": "Histórico completo",
}

_PERIOD_CODE_RE = re.compile(r"^(\d+)([my])$")


def period_label(period: str) -> str:
    """Convierte un codigo de periodo en texto legible."""
    if period in _PERIOD_LABELS:
        return _PERIOD_LABELS[period]
    m = _PERIOD_CODE_RE.match(period)
    if m:
        n, unit = m.group(1), m.group(2)
        if unit == "y":
            return f"{n} año{'s' if int(n) != 1 else ''}"
        return f"{n} mes{'es' if int(n) != 1 else ''}"
    return period


def data_source_badge(source: str) -> tuple[str, str]:
    """Retorna (etiqueta, severidad) para el origen de datos."""
    if source == "yfinance":
        return "Datos en tiempo real (yfinance / Yahoo Finance)", "success"
    if source == "cache":
        return "Datos desde cache local (yfinance / Yahoo Finance)", "info"
    return (
        "Datos simulados — activo no identificado en las fuentes disponibles",
        "warning",
    )


def groq_status() -> tuple[str, str]:
    """Retorna (etiqueta, severidad) para el estado del LLM."""
    from luzia_finance.config import GROQ_API_KEY, USE_LLM

    if USE_LLM and GROQ_API_KEY:
        return "LLM activo (Groq / qwen3-32b)", "success"
    return "Modo local — sin LLM activo", "warning"


def show_alert(label: str, severity: str) -> None:
    """Muestra st.success/info/warning segun severidad."""
    fn = {"success": st.success, "info": st.info, "warning": st.warning}.get(
        severity, st.info
    )
    fn(label)
