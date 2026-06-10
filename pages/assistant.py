"""El asistente financiero ahora esta integrado en la pagina principal."""

import streamlit as st

st.title("Asistente financiero")
st.info(
    "El asistente financiero ahora esta integrado en la **pagina principal**. "
    "Escribe tus preguntas directamente desde la home para obtener respuestas educativas, "
    "interpretar el analisis activo o analizar nuevas empresas.",
)
st.page_link("app.py", label="Ir al asistente principal")
