from abc import ABC, abstractmethod
from typing import Any


class LLMProvider(ABC):
    """Single swappable LLM provider interface for all LangGraph agents."""

    provider_name: str
    model_name: str

    @abstractmethod
    async def generate_text(self, system_prompt: str, user_prompt: str, temperature: float = 0.3) -> str:
        """Return plain text completion."""

    @abstractmethod
    async def generate_json(
        self, system_prompt: str, user_prompt: str, temperature: float = 0.2
    ) -> dict[str, Any]:
        """Return parsed JSON object from the model."""
