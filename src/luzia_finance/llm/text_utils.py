"""Utilidades de texto para respuestas del LLM."""


def ensure_complete_sentence(text: str) -> str:
    """Trunca el texto a la ultima oracion completa si termina de forma abrupta.

    Evita que respuestas cortadas por max_tokens muestren frases incompletas.
    Si el texto ya termina con puntuacion de cierre, lo devuelve sin cambios.
    Si no hay ningun punto de cierre en el texto, lo devuelve sin modificar.
    """
    stripped = text.rstrip()
    if not stripped:
        return stripped
    if stripped[-1] in ".?!…":
        return stripped
    for i in range(len(stripped) - 1, -1, -1):
        if stripped[i] in ".?!":
            return stripped[: i + 1]
    return stripped
