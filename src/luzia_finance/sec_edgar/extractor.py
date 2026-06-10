"""Extrae secciones relevantes del HTML de un 10-K."""

import logging
import re

from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

_SECTION_PATTERNS: list[tuple[str, list[str]]] = [
    ("Item 1", [r"item\s+1[^a-z0-9]", r"item\s+1\."]),
    ("Item 1A", [r"item\s+1a[^a-z0-9]", r"item\s+1a\."]),
    ("Item 7", [r"item\s+7[^a-z0-9]", r"item\s+7\."]),
    ("Item 7A", [r"item\s+7a[^a-z0-9]", r"item\s+7a\."]),
]

_MAX_SECTION_CHARS = 150_000


def html_to_text(html: str) -> str:
    """Convierte HTML a texto plano eliminando etiquetas."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "head"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def extract_sections(html: str) -> dict[str, str]:
    """
    Extrae secciones Item 1, 1A, 7 y 7A del HTML de un 10-K.
    Si no detecta secciones, devuelve {'Full Document': texto_completo}.
    """
    text = html_to_text(html)
    lines = text.split("\n")

    section_starts: list[tuple[str, int]] = []
    for line_idx, line in enumerate(lines):
        line_lower = line.lower().strip()
        for section_name, patterns in _SECTION_PATTERNS:
            for pat in patterns:
                if re.search(pat, line_lower):
                    section_starts.append((section_name, line_idx))
                    break

    # Keep first occurrence of each section name
    seen: set[str] = set()
    unique_starts: list[tuple[str, int]] = []
    for name, idx in section_starts:
        if name not in seen:
            seen.add(name)
            unique_starts.append((name, idx))

    if not unique_starts:
        logger.info("No se detectaron secciones. Usando documento completo.")
        return {"Full Document": text[:_MAX_SECTION_CHARS]}

    sections: dict[str, str] = {}
    for i, (name, start) in enumerate(unique_starts):
        end = unique_starts[i + 1][1] if i + 1 < len(unique_starts) else len(lines)
        content = "\n".join(lines[start:end]).strip()
        sections[name] = content[:_MAX_SECTION_CHARS]

    logger.info("Secciones extraidas del 10-K: %s", list(sections.keys()))
    return sections
