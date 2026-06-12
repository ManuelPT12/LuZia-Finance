"""Tema Plotly verde oscuro centralizado para todos los graficos.

Registra una plantilla `luzia_green` que se compone sobre `plotly_dark` para
que todas las figuras compartan fondo, rejilla, tipografia y paleta coherentes.
"""

from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio

# Fondo y tipografia.
PAPER_BG = "#06130D"
PLOT_BG = "#0D2218"
FONT_COLOR = "#FFFFFF"
GRID_COLOR = "rgba(167, 199, 181, 0.15)"
ZERO_COLOR = "rgba(167, 199, 181, 0.30)"

# Paleta comparativa diferenciable (hasta 6 activos con contraste suficiente).
COMPARISON_COLORS = [
    "#22C55E",
    "#86EFAC",
    "#16A34A",
    "#4ADE80",
    "#A7F3D0",
    "#15803D",
]

# Reservados para semantica concreta.
COLOR_LOSS = "#EF4444"
COLOR_WARNING = "#F59E0B"

_TEMPLATE_NAME = "luzia_green"


def _build_template() -> go.layout.Template:
    tmpl = go.layout.Template()
    tmpl.layout = go.Layout(
        paper_bgcolor=PAPER_BG,
        plot_bgcolor=PLOT_BG,
        font=dict(color=FONT_COLOR),
        colorway=COMPARISON_COLORS,
        xaxis=dict(
            gridcolor=GRID_COLOR,
            zerolinecolor=ZERO_COLOR,
            linecolor=GRID_COLOR,
        ),
        yaxis=dict(
            gridcolor=GRID_COLOR,
            zerolinecolor=ZERO_COLOR,
            linecolor=GRID_COLOR,
        ),
        legend=dict(font=dict(color=FONT_COLOR)),
        hoverlabel=dict(
            bgcolor="#163A28",
            font=dict(color=FONT_COLOR),
            bordercolor="rgba(74,222,128,0.55)",
        ),
    )
    return tmpl


pio.templates[_TEMPLATE_NAME] = _build_template()

# Composicion: base oscura de Plotly + nuestras sobrescrituras verdes.
LUZIA_TEMPLATE = f"plotly_dark+{_TEMPLATE_NAME}"
