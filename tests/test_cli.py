"""Tests del CLI Typer. Sin llamadas reales al orquestador — todo mockeado."""

from unittest.mock import patch

from typer.testing import CliRunner

from luzia_finance.main import app

runner = CliRunner()


# ---------------------------------------------------------------------------
# Opciones requeridas
# ---------------------------------------------------------------------------


def test_no_args_fails():
    result = runner.invoke(app, [])
    assert result.exit_code != 0


def test_missing_ticker_fails():
    result = runner.invoke(app, ["--question", "riesgos principales", "--period", "1y"])
    assert result.exit_code != 0


def test_missing_question_fails():
    result = runner.invoke(app, ["--ticker", "AAPL", "--period", "1y"])
    assert result.exit_code != 0


# ---------------------------------------------------------------------------
# Invocacion valida
# ---------------------------------------------------------------------------


def test_valid_invocation_exits_zero(tmp_path):
    fake_report = tmp_path / "report.md"
    fake_report.write_text("# Informe")
    with patch("luzia_finance.main.run", return_value=fake_report):
        result = runner.invoke(app, ["--ticker", "AAPL", "--question", "riesgos"])
    assert result.exit_code == 0


def test_output_shows_report_path(tmp_path):
    fake_report = tmp_path / "report.md"
    fake_report.write_text("# Informe")
    with patch("luzia_finance.main.run", return_value=fake_report):
        result = runner.invoke(app, ["--ticker", "AAPL", "--question", "riesgos"])
    assert str(fake_report) in result.output


def test_output_shows_ticker_uppercase(tmp_path):
    fake_report = tmp_path / "report.md"
    fake_report.write_text("# Informe")
    with patch("luzia_finance.main.run", return_value=fake_report):
        result = runner.invoke(app, ["--ticker", "msft", "--question", "riesgos"])
    assert "MSFT" in result.output


# ---------------------------------------------------------------------------
# Flags cortos
# ---------------------------------------------------------------------------


def test_short_flags_work(tmp_path):
    fake_report = tmp_path / "report.md"
    fake_report.write_text("# Informe")
    with patch("luzia_finance.main.run", return_value=fake_report):
        result = runner.invoke(app, ["-t", "TSLA", "-q", "riesgos EV", "-p", "6m"])
    assert result.exit_code == 0


# ---------------------------------------------------------------------------
# Periodo por defecto
# ---------------------------------------------------------------------------


def test_default_period_is_1y(tmp_path):
    fake_report = tmp_path / "report.md"
    fake_report.write_text("# Informe")
    with patch("luzia_finance.main.run") as mock_run:
        mock_run.return_value = fake_report
        runner.invoke(app, ["--ticker", "AAPL", "--question", "riesgos"])
    mock_run.assert_called_once_with(ticker="AAPL", question="riesgos", period="1y")


# ---------------------------------------------------------------------------
# Errores del orquestador
# ---------------------------------------------------------------------------


def test_orchestrator_error_exits_code_1():
    from luzia_finance.core.orchestrator import OrchestratorError

    with patch(
        "luzia_finance.main.run", side_effect=OrchestratorError("periodo invalido")
    ):
        result = runner.invoke(app, ["--ticker", "AAPL", "--question", "riesgos"])
    assert result.exit_code == 1


def test_invalid_period_propagates_as_error():
    from luzia_finance.core.orchestrator import OrchestratorError

    with patch(
        "luzia_finance.main.run",
        side_effect=OrchestratorError("Periodo no valido: 'abc'"),
    ):
        result = runner.invoke(
            app, ["--ticker", "AAPL", "--question", "riesgos", "--period", "abc"]
        )
    assert result.exit_code == 1


# ---------------------------------------------------------------------------
# Help
# ---------------------------------------------------------------------------


def test_help_flag_exits_zero():
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0


def test_help_mentions_ticker():
    result = runner.invoke(app, ["--help"])
    assert "ticker" in result.output.lower()


def test_help_mentions_period():
    result = runner.invoke(app, ["--help"])
    assert "period" in result.output.lower()
