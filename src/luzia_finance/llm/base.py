from abc import ABC, abstractmethod


class LLMProvider(ABC):
    """Abstraccion minima para proveedores LLM."""

    @abstractmethod
    def complete(self, system: str, user: str) -> str:
        """Envia system + user prompt y devuelve el texto de la respuesta."""

    @property
    @abstractmethod
    def model(self) -> str:
        """Identificador del modelo utilizado."""


class LLMError(Exception):
    """Error generico de proveedor LLM."""
