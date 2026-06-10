"""Proveedor Groq. La API key se lee exclusivamente desde config, nunca hardcodeada."""

import logging
import re

from luzia_finance.llm.base import LLMError, LLMProvider

logger = logging.getLogger(__name__)

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)
_MAX_TOKENS = 3000
_TEMPERATURE = 0.3


def _strip_think(text: str) -> str:
    return _THINK_RE.sub("", text).strip()


class GroqProvider(LLMProvider):
    def __init__(self, api_key: str, model: str) -> None:
        if not api_key:
            raise LLMError("GROQ_API_KEY no esta configurada.")
        try:
            from groq import Groq
        except ImportError as exc:
            raise LLMError("groq no instalado. Ejecuta: pip install groq") from exc

        self._client = Groq(api_key=api_key)
        self._model = model

    @property
    def model(self) -> str:
        return self._model

    def complete(self, system: str, user: str) -> str:
        logger.info("LLM request: model=%s", self._model)
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=_TEMPERATURE,
                max_tokens=_MAX_TOKENS,
            )
        except Exception as exc:
            raise LLMError(f"Groq API error: {exc}") from exc

        content = response.choices[0].message.content or ""
        content = _strip_think(content)
        logger.info("LLM response: %d chars", len(content))
        return content
