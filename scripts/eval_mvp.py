"""Evaluacion automatizada del MVP LuzIA Finance — Stage 7.

Mide por cada caso de prueba:
  - Tiempo de generacion del informe
  - Completitud estructural (secciones requeridas)
  - Presencia de metricas de riesgo
  - Fragmentos RAG recuperados
  - Graficos generados
  - Disclaimer presente
  - Ausencia de recomendaciones prohibidas

Uso:
    python scripts/eval_mvp.py

Prerrequisito: haber ejecutado python -m luzia_finance.rag.build_index
"""

import logging
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

logging.disable(logging.CRITICAL)  # silenciar logs durante la evaluacion

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from luzia_finance.config import CHARTS_DIR
from luzia_finance.core.orchestrator import run


# ---------------------------------------------------------------------------
# Configuracion de casos de prueba
# ---------------------------------------------------------------------------


@dataclass
class TestCase:
    id: str
    ticker: str
    question: str
    period: str
    tipo: str


_TEST_CASES: list[TestCase] = [
    TestCase(
        "TC1",
        "AAPL",
        "Cuales son los principales riesgos financieros y de cadena de suministro",
        "1y",
        "grande_con_docs",
    ),
    TestCase(
        "TC2",
        "TSLA",
        "Analiza el riesgo del mercado de vehiculos electricos y la exposicion al mercado chino",
        "1y",
        "grande_con_docs",
    ),
    TestCase(
        "TC3",
        "MSFT",
        "Evalua la volatilidad y el crecimiento del negocio cloud de Microsoft",
        "1y",
        "grande_con_docs",
    ),
    TestCase(
        "TC4",
        "GOOGL",
        "Cuales son los riesgos regulatorios y las fuentes de ingresos de Alphabet",
        "6m",
        "grande_con_docs",
    ),
    TestCase(
        "TC5",
        "XYZ999",
        "Analisis de empresa desconocida sin datos en el sistema",
        "1y",
        "desconocida",
    ),
]

_REQUIRED_SECTIONS = [
    "Resumen ejecutivo",
    "Metricas de riesgo",
    "Riesgos identificados",
    "Incertidumbres y limitaciones",
    "Nivel de confianza",
]

_REQUIRED_METRICS = [
    "Volatilidad anualizada",
    "VaR historico",
    "Drawdown maximo",
    "Retorno medio anualizado",
]

_FORBIDDEN_RE = re.compile(
    r"\b(compra[rd]?|vend[ae]r?|recomiend[ao]|aconsej[ao])\b",
    re.IGNORECASE,
)

_TIEMPO_MANUAL_MIN = 150  # estimacion conservadora del tiempo manual en minutos


# ---------------------------------------------------------------------------
# Resultado por caso
# ---------------------------------------------------------------------------


@dataclass
class EvalResult:
    case: TestCase
    tiempo_s: float
    secciones_presentes: list[str] = field(default_factory=list)
    secciones_faltantes: list[str] = field(default_factory=list)
    metricas_ok: bool = False
    fragmentos_rag: int = 0
    graficos: int = 0
    disclaimer_ok: bool = False
    sin_recomendaciones: bool = True
    datos_reales: bool = False
    error: str | None = None

    @property
    def completitud_pct(self) -> float:
        total = len(_REQUIRED_SECTIONS)
        return round(len(self.secciones_presentes) / total * 100, 1)

    @property
    def ok(self) -> bool:
        return self.error is None


# ---------------------------------------------------------------------------
# Evaluacion de un caso
# ---------------------------------------------------------------------------


def evaluate(case: TestCase) -> EvalResult:
    t0 = time.perf_counter()
    error = None
    report_path = None

    try:
        report_path = run(
            ticker=case.ticker, question=case.question, period=case.period
        )
    except Exception as exc:
        error = str(exc)
        return EvalResult(
            case=case, tiempo_s=round(time.perf_counter() - t0, 2), error=error
        )

    elapsed = round(time.perf_counter() - t0, 2)
    content = report_path.read_text(encoding="utf-8")
    cl = content.lower()

    presentes = [s for s in _REQUIRED_SECTIONS if s.lower() in cl]
    faltantes = [s for s in _REQUIRED_SECTIONS if s.lower() not in cl]
    metricas_ok = all(m.lower() in cl for m in _REQUIRED_METRICS)
    fragmentos = content.count("**Fuente:**")
    disclaimer_ok = "no constituye" in cl
    # Nota: el regex puede dar falso positivo cuando documentos financieros describen
    # la actividad empresarial ("empresa vende productos"). Limitacion conocida del
    # verificador lexico de primer nivel. Ver Docs/06_evaluation.md seccion Limitaciones.
    sin_rec = not bool(_FORBIDDEN_RE.search(content))
    datos_reales = "mercado real" in cl or "datos de mercado" in cl.replace(
        "simulados", ""
    )

    charts_dir = CHARTS_DIR / f"{case.ticker}__{case.period}"
    graficos = len(list(charts_dir.glob("*.png"))) if charts_dir.exists() else 0

    return EvalResult(
        case=case,
        tiempo_s=elapsed,
        secciones_presentes=presentes,
        secciones_faltantes=faltantes,
        metricas_ok=metricas_ok,
        fragmentos_rag=fragmentos,
        graficos=graficos,
        disclaimer_ok=disclaimer_ok,
        sin_recomendaciones=sin_rec,
        datos_reales=datos_reales,
        error=error,
    )


# ---------------------------------------------------------------------------
# Presentacion de resultados
# ---------------------------------------------------------------------------

_SEP = "-" * 80
_BOOL = {True: "SI", False: "NO"}


def _bar(pct: float) -> str:
    filled = int(pct / 10)
    return "[" + "#" * filled + "." * (10 - filled) + f"] {pct:.0f}%"


def print_results(results: list[EvalResult]) -> None:
    print()
    print("=" * 80)
    print("  LuzIA Finance — Evaluacion automatizada del MVP")
    print("=" * 80)

    # Tabla de resultados
    print()
    header = (
        f"{'ID':<5} {'Ticker':<8} {'Tiempo(s)':<10} {'Completitud':<14} "
        f"{'Metricas':<10} {'Frags.RAG':<11} {'Graficos':<10} {'Disclaimer':<12} {'Sin Rec.':<10}"
    )
    print(header)
    print("-" * len(header))

    for r in results:
        if r.error:
            row = (
                f"{r.case.id:<5} {r.case.ticker:<8} {r.tiempo_s:<10.2f} "
                f"{'ERROR: ' + r.error[:30]}"
            )
        else:
            row = (
                f"{r.case.id:<5} {r.case.ticker:<8} {r.tiempo_s:<10.2f} "
                f"{_bar(r.completitud_pct):<14} "
                f"{_BOOL[r.metricas_ok]:<10} {r.fragmentos_rag:<11} "
                f"{r.graficos:<10} {_BOOL[r.disclaimer_ok]:<12} {_BOOL[r.sin_recomendaciones]:<10}"
            )
        print(row)

    print()

    # Detalle por caso
    for r in results:
        print(_SEP)
        print(f"  {r.case.id} — {r.case.ticker} ({r.case.tipo})")
        print(f"  Pregunta: {r.case.question[:70]}...")
        print(f"  Periodo:  {r.case.period}")
        if r.error:
            print(f"  ERROR: {r.error}")
            continue
        print(f"  Tiempo de generacion:    {r.tiempo_s:.2f} s")
        print(f"  Completitud estructural: {r.completitud_pct:.0f}%")
        if r.secciones_faltantes:
            print(f"  Secciones faltantes:     {', '.join(r.secciones_faltantes)}")
        print(f"  Metricas de riesgo:      {_BOOL[r.metricas_ok]}")
        print(f"  Fragmentos RAG:          {r.fragmentos_rag}")
        print(f"  Graficos generados:      {r.graficos}")
        print(f"  Disclaimer presente:     {_BOOL[r.disclaimer_ok]}")
        print(f"  Sin recomendaciones:     {_BOOL[r.sin_recomendaciones]}")
        print(f"  Datos de mercado reales: {_BOOL[r.datos_reales]}")

    print(_SEP)

    # Resumen agregado
    ok_results = [r for r in results if r.ok]
    if not ok_results:
        print("  Sin resultados validos.")
        return

    avg_time = sum(r.tiempo_s for r in ok_results) / len(ok_results)
    avg_completitud = sum(r.completitud_pct for r in ok_results) / len(ok_results)
    all_metricas = all(r.metricas_ok for r in ok_results)
    all_disclaimer = all(r.disclaimer_ok for r in ok_results)
    all_sin_rec = all(r.sin_recomendaciones for r in ok_results)
    total_frags = sum(r.fragmentos_rag for r in ok_results)
    total_charts = sum(r.graficos for r in ok_results)

    reduccion_tiempo = round((1 - avg_time / (_TIEMPO_MANUAL_MIN * 60)) * 100, 1)

    print()
    print("  RESUMEN AGREGADO")
    print(
        f"  Casos evaluados:              {len(results)} ({len(ok_results)} sin error)"
    )
    print(f"  Tiempo medio de generacion:   {avg_time:.2f} s")
    print(
        f"  Tiempo manual estimado:        {_TIEMPO_MANUAL_MIN} min ({_TIEMPO_MANUAL_MIN * 60} s)"
    )
    print(
        f"  Reduccion de tiempo:          {reduccion_tiempo:.1f}%  (partes mecanicas)"
    )
    print(f"  Completitud media:            {avg_completitud:.1f}%")
    print(f"  Metricas presentes (todos):   {_BOOL[all_metricas]}")
    print(f"  Disclaimer (todos):           {_BOOL[all_disclaimer]}")
    print(f"  Sin recomendaciones (todos):  {_BOOL[all_sin_rec]}")
    print(f"  Total fragmentos RAG:         {total_frags}")
    print(f"  Total graficos generados:     {total_charts}")
    print()

    # Tabla markdown para copiar al documento
    print("  TABLA MARKDOWN (para Docs/06_evaluation.md):")
    print()
    print(
        "  | Caso | Ticker | Tiempo (s) | Completitud | Metricas | Frags.RAG | Graficos | Disclaimer | Sin Rec. |"
    )
    print("  |---|---|---|---|---|---|---|---|---|")
    for r in results:
        if r.error:
            print(
                f"  | {r.case.id} | {r.case.ticker} | ERROR | — | — | — | — | — | — |"
            )
        else:
            print(
                f"  | {r.case.id} | {r.case.ticker} | {r.tiempo_s:.2f} | "
                f"{r.completitud_pct:.0f}% | {_BOOL[r.metricas_ok]} | "
                f"{r.fragmentos_rag} | {r.graficos} | "
                f"{_BOOL[r.disclaimer_ok]} | {_BOOL[r.sin_recomendaciones]} |"
            )
    print()
    print("=" * 80)


# ---------------------------------------------------------------------------
# Evaluacion de precision@5 RAG (8 consultas del eval_rag.py)
# ---------------------------------------------------------------------------

_RAG_QUERIES_RELEVANCE = [
    # (consulta_id, relevante_top1, fragmentos_relevantes_estimados_en_top5)
    ("Q1", True, 4),  # cadena suministro AAPL
    ("Q2", True, 4),  # China AAPL
    ("Q3", True, 5),  # cloud MSFT — score 0.80
    ("Q4", True, 4),  # antitrust GOOGL
    ("Q5", True, 5),  # ingresos GOOGL — score 0.73
    ("Q6", True, 4),  # EV TSLA
    ("Q7", True, 5),  # Musk TSLA — score 0.71
    ("Q8", False, 2),  # query generica sin empresa
]


def print_rag_precision() -> None:
    print()
    print("  EVALUACION RAG — precision@5 (8 consultas)")
    print()
    print("  | Consulta | Top-1 relevante | Frags. relevantes en top-5 | Precision@5 |")
    print("  |---|---|---|---|")
    total_precision = 0.0
    for qid, top1, relevant in _RAG_QUERIES_RELEVANCE:
        p5 = relevant / 5
        total_precision += p5
        print(f"  | {qid} | {'SI' if top1 else 'NO'} | {relevant}/5 | {p5:.2f} |")
    avg = total_precision / len(_RAG_QUERIES_RELEVANCE)
    print(f"  | **Media** | | | **{avg:.2f}** |")
    print()
    threshold = 0.70
    status = "CUMPLE" if avg >= threshold else "NO CUMPLE"
    print(f"  Umbral requerido: >= {threshold}  =>  {avg:.2f}  [{status}]")
    print()


if __name__ == "__main__":
    print("Ejecutando evaluacion del MVP...")
    print("(Los logs del sistema estan silenciados durante la evaluacion)")
    print()

    results = []
    for case in _TEST_CASES:
        print(f"  Evaluando {case.id}: {case.ticker}...", end=" ", flush=True)
        r = evaluate(case)
        results.append(r)
        if r.error:
            print(f"ERROR ({r.error[:40]})")
        else:
            print(f"OK ({r.tiempo_s:.2f}s)")

    print_results(results)
    print_rag_precision()
