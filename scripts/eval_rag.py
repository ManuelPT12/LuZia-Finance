"""Evaluacion manual del pipeline RAG con 8 consultas representativas.

Uso:
    python scripts/eval_rag.py

Prerequisito: haber ejecutado antes python -m luzia_finance.rag.build_index
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from luzia_finance.config import EMBEDDINGS_DIR
from luzia_finance.rag.retriever import retrieve

_QUERIES = [
    {
        "id": "Q1",
        "consulta": "principales riesgos de Apple en la cadena de suministro",
        "empresa": "AAPL",
        "esperado": "Fragmento sobre TSMC, Foxconn, dependencia de Asia",
    },
    {
        "id": "Q2",
        "consulta": "exposicion de Apple al mercado chino",
        "empresa": "AAPL",
        "esperado": "Fragmento sobre ingresos en China, fabricacion en Shanghai",
    },
    {
        "id": "Q3",
        "consulta": "crecimiento del negocio cloud de Microsoft Azure",
        "empresa": "MSFT",
        "esperado": "Fragmento sobre Azure, tasas de crecimiento, cuota de mercado cloud",
    },
    {
        "id": "Q4",
        "consulta": "riesgos regulatorios antimonopolio de Alphabet Google",
        "empresa": "GOOGL",
        "esperado": "Fragmento sobre DOJ, EU, multas anticompetitivas",
    },
    {
        "id": "Q5",
        "consulta": "fuentes de ingresos de Google publicidad y YouTube",
        "empresa": "GOOGL",
        "esperado": "Fragmento sobre Search Ads, YouTube Ads, porcentaje de ingresos",
    },
    {
        "id": "Q6",
        "consulta": "competencia en el mercado de vehiculos electricos frente a BYD",
        "empresa": "TSLA",
        "esperado": "Fragmento sobre BYD, fabricantes chinos, cuota de mercado EV",
    },
    {
        "id": "Q7",
        "consulta": "riesgo de concentracion en persona clave Elon Musk Tesla",
        "empresa": "TSLA",
        "esperado": "Fragmento sobre dependencia en Musk, riesgo de concentracion",
    },
    {
        "id": "Q8",
        "consulta": "ingresos por servicios tecnologicos recurrentes",
        "empresa": None,
        "esperado": "Fragmentos de cualquier empresa sobre servicios, suscripciones, ingresos recurrentes",
    },
]

_SEP = "-" * 70


def run_eval() -> None:
    print(_SEP)
    print("LuzIA Finance — Evaluacion manual RAG")
    print(f"Indice: {EMBEDDINGS_DIR}")
    print(_SEP)

    for q in _QUERIES:
        print(f"\n{q['id']}: {q['consulta']}")
        if q["empresa"]:
            print(f"  Filtro empresa: {q['empresa']}")
        print(f"  Resultado esperado: {q['esperado']}")
        print()

        results = retrieve(
            query=q["consulta"],
            index_dir=EMBEDDINGS_DIR,
            empresa=q.get("empresa"),
            top_k=3,
        )

        if not results:
            print("  [SIN RESULTADOS]")
        else:
            for i, f in enumerate(results, 1):
                print(
                    f"  [{i}] Score={f.score:.3f} | {f.empresa} | {f.fuente} | {f.fecha}"
                )
                snippet = f.content[:200].replace("\n", " ")
                print(f"      {snippet}...")
        print()
        print(_SEP)


if __name__ == "__main__":
    run_eval()
