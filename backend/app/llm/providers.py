import json
import re
from typing import Any

import httpx

from app.llm.base import LLMProvider


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    text = raw_text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        parsed = json.loads(text[start : end + 1])
        if isinstance(parsed, dict):
            return parsed
    raise ValueError(f"LLM did not return a valid JSON object: {raw_text[:200]}")


class GeminiProvider(LLMProvider):
    provider_name = "gemini"

    def __init__(self, api_key: str, model_name: str = "gemini-2.5-flash") -> None:
        if not api_key:
            raise RuntimeError("LLM_API_KEY is required for Gemini provider.")
        self.api_key = api_key
        self.model_name = model_name

    async def generate_text(self, system_prompt: str, user_prompt: str, temperature: float = 0.3) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model_name}:generateContent?key={self.api_key}"
        )
        body = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": temperature},
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(url, json=body)
            resp.raise_for_status()
            data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]

    async def generate_json(
        self, system_prompt: str, user_prompt: str, temperature: float = 0.2
    ) -> dict[str, Any]:
        raw = await self.generate_text(
            system_prompt + "\nRespond strictly with a single JSON object.",
            user_prompt,
            temperature=temperature,
        )
        return _extract_json_object(raw)


class OpenAIProvider(LLMProvider):
    provider_name = "openai"

    def __init__(self, api_key: str, model_name: str = "gpt-4o-mini") -> None:
        if not api_key:
            raise RuntimeError("LLM_API_KEY is required for OpenAI provider.")
        self.api_key = api_key
        self.model_name = model_name

    async def generate_text(self, system_prompt: str, user_prompt: str, temperature: float = 0.3) -> str:
        body = {
            "model": self.model_name,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=body,
            )
            resp.raise_for_status()
            data = resp.json()
        return data["choices"][0]["message"]["content"]

    async def generate_json(
        self, system_prompt: str, user_prompt: str, temperature: float = 0.2
    ) -> dict[str, Any]:
        raw = await self.generate_text(
            system_prompt + "\nRespond strictly with a single JSON object.",
            user_prompt,
            temperature=temperature,
        )
        return _extract_json_object(raw)


class AnthropicProvider(LLMProvider):
    provider_name = "anthropic"

    def __init__(self, api_key: str, model_name: str = "claude-3-5-sonnet-latest") -> None:
        if not api_key:
            raise RuntimeError("LLM_API_KEY is required for Anthropic provider.")
        self.api_key = api_key
        self.model_name = model_name

    async def generate_text(self, system_prompt: str, user_prompt: str, temperature: float = 0.3) -> str:
        body = {
            "model": self.model_name,
            "max_tokens": 1024,
            "temperature": temperature,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": self.api_key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json=body,
            )
            resp.raise_for_status()
            data = resp.json()
        return data["content"][0]["text"]

    async def generate_json(
        self, system_prompt: str, user_prompt: str, temperature: float = 0.2
    ) -> dict[str, Any]:
        raw = await self.generate_text(
            system_prompt + "\nRespond strictly with a single JSON object.",
            user_prompt,
            temperature=temperature,
        )
        return _extract_json_object(raw)


class OllamaProvider(LLMProvider):
    provider_name = "ollama"

    def __init__(self, base_url: str, model_name: str = "llama3.1") -> None:
        self.base_url = base_url.rstrip("/")
        self.model_name = model_name

    async def generate_text(self, system_prompt: str, user_prompt: str, temperature: float = 0.3) -> str:
        body = {
            "model": self.model_name,
            "stream": False,
            "options": {"temperature": temperature},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(f"{self.base_url}/api/chat", json=body)
            resp.raise_for_status()
            data = resp.json()
        return data["message"]["content"]

    async def generate_json(
        self, system_prompt: str, user_prompt: str, temperature: float = 0.2
    ) -> dict[str, Any]:
        raw = await self.generate_text(
            system_prompt + "\nRespond strictly with a single JSON object.",
            user_prompt,
            temperature=temperature,
        )
        return _extract_json_object(raw)
