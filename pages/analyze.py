"""Pagina de analisis — redirige a manual_analysis.py."""

import streamlit as st

st.title("Analisis manual")
st.info(
    "Esta pagina ha sido reemplazada por **Analisis manual**. "
    "Usa el enlace siguiente para acceder al formulario completo."
)
st.page_link("pages/manual_analysis.py", label="Ir a Analisis manual")
