"""Tests de la identidad visual verde financiero (CSS y tema centralizados)."""

from luzia_finance.utils.ui_styles import PALETTE, _CSS, render_hero
from luzia_finance.visualization.theme import (
    COMPARISON_COLORS,
    LUZIA_TEMPLATE,
    PAPER_BG,
    PLOT_BG,
)


class TestCssVariables:
    def test_root_variables_present(self):
        for var in (
            "--bg-main: #06130D",
            "--bg-sidebar: #081A12",
            "--bg-card: #0D2218",
            "--bg-input: #10291E",
            "--bg-elevated: #163A28",
            "--green-primary: #22C55E",
            "--green-bright: #4ADE80",
            "--green-deep: #15803D",
            "--green-muted: #86EFAC",
            "--green-soft: #DCFCE7",
            "--text-primary: #FFFFFF",
            "--text-secondary: #D1FAE5",
            "--text-muted: #A7C7B5",
            "--warning: #F59E0B",
            "--danger: #EF4444",
            "--info: #38BDF8",
        ):
            assert var in _CSS

    def test_dark_background_applied(self):
        assert "background: var(--bg-main)" in _CSS

    def test_white_primary_text(self):
        assert "--text-primary: #FFFFFF" in _CSS
        assert "color: var(--text-primary)" in _CSS

    def test_input_dark_green(self):
        assert "background: var(--bg-input)" in _CSS

    def test_green_accent_on_buttons(self):
        assert "var(--green-primary)" in _CSS
        assert "var(--green-bright)" in _CSS

    def test_user_avatar_not_red(self):
        # El avatar del usuario debe ser verde neutro, nunca rojo.
        assert "chatAvatarIcon-user" in _CSS
        assert "var(--green-deep)" in _CSS

    def test_no_legacy_blue_brand(self):
        for blue in ("#1D4ED8", "#3B82F6", "#0A1628", "#1A2744", "#1E3A5F"):
            assert blue not in _CSS


class TestPaletteModule:
    def test_palette_centralized(self):
        assert PALETTE["bg_main"] == "#06130D"
        assert PALETTE["green_primary"] == "#22C55E"
        assert PALETTE["text_primary"] == "#FFFFFF"

    def test_hero_no_blue(self):
        # render_hero no debe emitir azules corporativos heredados.
        captured = {}

        import luzia_finance.utils.ui_styles as styles

        orig = styles.st.markdown
        styles.st.markdown = lambda html, **k: captured.setdefault("html", html)
        try:
            render_hero("LuzIA Finance", "Asistente educativo")
        finally:
            styles.st.markdown = orig
        html = captured.get("html", "")
        for blue in ("#1D4ED8", "#3B82F6", "#1E3A5F"):
            assert blue not in html
        assert "#22C55E" in html or "#15803D" in html or "#14532D" in html


class TestPlotlyTheme:
    def test_dark_backgrounds(self):
        assert PAPER_BG == "#06130D"
        assert PLOT_BG == "#0D2218"

    def test_template_registered(self):
        import plotly.io as pio

        assert "luzia_green" in pio.templates
        assert LUZIA_TEMPLATE.startswith("plotly_dark+")

    def test_comparison_colors_differentiable(self):
        assert len(COMPARISON_COLORS) >= 6
        assert len(set(COMPARISON_COLORS)) == len(COMPARISON_COLORS)
        assert "#22C55E" in COMPARISON_COLORS
