import csv
import io
import zipfile

from luzia_finance.comparison.schema import AssetComparison, ComparisonResult


def generate_comparison_zip(result: ComparisonResult) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("comparison_report.md", _build_markdown(result).encode("utf-8"))
        for asset in result.assets:
            csv_name = f"{asset.ticker}_base100.csv"
            zf.writestr(csv_name, _build_csv(asset).encode("utf-8"))
    return buffer.getvalue()


def _build_markdown(result: ComparisonResult) -> str:
    tickers_str = " vs ".join(a.ticker for a in result.assets)
    lines = [
        f"# Comparacion de activos: {tickers_str}",
        "",
        f"Periodo: {result.period}  ",
        f"Sesiones comunes: {result.sessions_count}  ",
        f"Generado: {result.generated_at}",
        "",
    ]

    if result.warning:
        lines += [f"> **Aviso:** {result.warning}", ""]

    lines += [
        "## Metricas comparativas",
        "",
        "| Activo | Nombre | Retorno total | Volatilidad anualizada | Max Drawdown |",
        "|--------|--------|:------------:|:--------------------:|:------------:|",
    ]
    for a in result.assets:
        sign = "+" if a.total_return_pct >= 0 else ""
        lines.append(
            f"| {a.ticker} | {a.name} "
            f"| {sign}{a.total_return_pct:.2f}% "
            f"| {a.annualized_volatility_pct:.2f}% "
            f"| {a.max_drawdown_pct:.2f}% |"
        )

    first_date = (
        result.assets[0].dates[0] if result.assets and result.assets[0].dates else "N/A"
    )
    lines += [
        "",
        "## Notas metodologicas",
        "",
        f"- Precios normalizados a base 100 en la primera sesion comun ({first_date}).",
        "- Retorno total: variacion desde el inicio del periodo.",
        "- Volatilidad: std muestral de retornos diarios anualizada (x sqrt(252)).",
        "- Max Drawdown: maxima caida pico-a-valle en el periodo.",
        "",
        "**Este informe es educativo. No constituye asesoramiento financiero.**",
    ]
    return "\n".join(lines)


def _build_csv(asset: AssetComparison) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["date", "close_base100"])
    for date, close in zip(asset.dates, asset.closes_base100):
        writer.writerow([date, f"{close:.4f}"])
    return output.getvalue()
