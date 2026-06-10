import re
from dataclasses import dataclass, field

# Periodos de referencia para la UI; la validacion acepta cualquier Ny/Nm o "max"
VALID_PERIODS = {"1m", "3m", "6m", "1y", "2y", "3y", "5y", "10y", "max"}

_TICKER_RE = re.compile(r"^[A-Za-z0-9.\-]{1,10}$")
_PERIOD_RE = re.compile(r"^\d+[my]$|^max$")


@dataclass
class ValidationResult:
    ok: bool
    errors: list[str] = field(default_factory=list)

    @property
    def error(self) -> str:
        return "; ".join(self.errors)


def validate_ticker(ticker: str) -> ValidationResult:
    if not ticker:
        return ValidationResult(ok=False, errors=["Ticker no puede estar vacio"])
    if not _TICKER_RE.match(ticker):
        return ValidationResult(
            ok=False,
            errors=[
                f"Ticker invalido: {ticker!r}. Solo letras, numeros, puntos y guiones (max 10 caracteres)"
            ],
        )
    return ValidationResult(ok=True)


def validate_period(period: str) -> ValidationResult:
    if not _PERIOD_RE.match(period):
        return ValidationResult(
            ok=False,
            errors=[
                f"Periodo no valido: {period!r}. "
                "Formato: numero seguido de 'm' (meses) o 'y' (anos), o 'max'. "
                "Ejemplos: 1m, 6m, 1y, 10y, 25y, max"
            ],
        )
    return ValidationResult(ok=True)


def validate_question(question: str) -> ValidationResult:
    if not question or not question.strip():
        return ValidationResult(ok=False, errors=["La pregunta no puede estar vacia"])
    return ValidationResult(ok=True)


def validate_input(ticker: str, question: str, period: str) -> ValidationResult:
    errors: list[str] = []
    for result in [
        validate_ticker(ticker),
        validate_period(period),
        validate_question(question),
    ]:
        if not result.ok:
            errors.extend(result.errors)
    return ValidationResult(ok=len(errors) == 0, errors=errors)
