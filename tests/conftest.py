"""Configuracion de pytest: aislamiento de los tests dependientes de red.

Por defecto se omiten los tests que acceden a internet en vivo (yfinance, Groq,
SEC EDGAR) o que descargan modelos de embeddings (Hugging Face / ChromaDB), para
que `pytest` ejecute solo la suite determinista sin tocar la red. Para incluirlos:

    pytest --run-network
"""

from pathlib import Path

import pytest

# Ficheros de test que dependen de red en vivo o de descarga de modelos.
# Documentado en Docs/AUDITORIA_FINAL.md (pendientes de mock/aislamiento futuro).
NETWORK_TEST_FILES = {
    "test_app.py",
    "test_chatbot.py",
    "test_orchestrator.py",
    "test_market_data.py",
    "test_sec_edgar.py",
    "test_groq_llm.py",
    "test_rag.py",
    "test_llm.py",
    "test_general_chat.py",
}


def pytest_addoption(parser):
    parser.addoption(
        "--run-network",
        action="store_true",
        default=False,
        help="Ejecuta tambien los tests que dependen de red / descarga de modelos.",
    )


def pytest_collection_modifyitems(config, items):
    if config.getoption("--run-network"):
        return
    skip_network = pytest.mark.skip(
        reason="test dependiente de red; usar --run-network para ejecutarlo"
    )
    for item in items:
        filename = Path(str(item.fspath)).name
        if filename in NETWORK_TEST_FILES:
            item.add_marker(skip_network)
