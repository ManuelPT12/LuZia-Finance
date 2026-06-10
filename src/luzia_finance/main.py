from typing import Annotated

import typer

from luzia_finance.core.orchestrator import OrchestratorError, run
from luzia_finance.utils.logging import setup_logging

app = typer.Typer(
    name="luzia-analyze",
    help="LuzIA Finance — soporte a la decision financiera.",
    add_completion=False,
)


@app.command()
def analyze(
    ticker: Annotated[
        str,
        typer.Option(
            "--ticker", "-t", help="Ticker del activo (ej. AAPL, TSLA, MSFT)."
        ),
    ],
    question: Annotated[
        str,
        typer.Option("--question", "-q", help="Pregunta de analisis sobre el activo."),
    ],
    period: Annotated[
        str,
        typer.Option("--period", "-p", help="Periodo historico: 1m 3m 6m 1y 2y 5y."),
    ] = "1y",
) -> None:
    setup_logging()

    typer.echo(f"Analizando {ticker.upper()} (periodo: {period})...")

    try:
        report_path = run(ticker=ticker, question=question, period=period)
        typer.echo(f"Informe generado: {report_path}")
    except OrchestratorError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
