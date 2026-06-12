"""Tests de ortografia UTF-8 en textos visibles en espanol."""

import re
from pathlib import Path

from luzia_finance.llm.intent_router import _period_label
from luzia_finance.ui.common import period_label

ROOT = Path(__file__).resolve().parent.parent

# Tokens que, en texto visible en espanol, siempre llevan tilde o ene.
_FORBIDDEN = (
    "historico",
    "maximo",
    "metricas",
    "interpretacion",
    "comparacion",
    "prediccion",
    "recomendacion",
    "investigacion",
    "academico",
    "informacion",
)


class TestPeriodLabels:
    def test_common_period_label_accented(self):
        assert period_label("1y") == "1 año"
        assert period_label("2y") == "2 años"
        assert period_label("max") == "Histórico completo"

    def test_router_period_label_accented(self):
        assert _period_label("1y") == "1 año"
        assert _period_label("5y") == "5 años"
        assert _period_label("max") == "Histórico completo"


class TestMethodologyVisibleText:
    def test_no_unaccented_tokens(self):
        # La pagina de metodologia es markdown integramente visible.
        text = (ROOT / "pages" / "methodology.py").read_text(encoding="utf-8").lower()
        for token in _FORBIDDEN:
            # Palabra completa: "interpretaciones" (plural) es correcto sin tilde.
            assert not re.search(rf"\b{token}\b", text), (
                f"Token sin tilde en metodologia: {token}"
            )


class TestHomeFixedStrings:
    def test_clean_clear_button(self):
        src = (ROOT / "pages" / "home.py").read_text(encoding="utf-8")
        assert "Limpiar conversación" in src
        assert "Limpiar conversacion" not in src

    def test_period_clarification_accented(self):
        src = (ROOT / "pages" / "home.py").read_text(encoding="utf-8")
        assert "histórico completo" in src
        assert "número de años" in src
