from __future__ import annotations

import os
from dataclasses import dataclass

import httpx

from agents.runtime.types import ChatModel


@dataclass
class OpenAIChatModel(ChatModel):
    api_key: str
    model: str = "gpt-4o-mini"
    base_url: str = "https://api.openai.com/v1"
    timeout_s: float = 60.0

    async def complete(self, *, system: str, messages: list[dict[str, str]]) -> str:
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, *messages],
            "temperature": 0.2,
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        async with httpx.AsyncClient(timeout=self.timeout_s) as client:
            r = await client.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
            r.raise_for_status()
            data = r.json()
            return data["choices"][0]["message"]["content"]


@dataclass
class GeminiChatModel(ChatModel):
    api_key: str
    model: str = "gemini-1.5-flash"
    base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    timeout_s: float = 60.0

    async def complete(self, *, system: str, messages: list[dict[str, str]]) -> str:
        # Gemini generateContent accepts "contents" with parts; we fold system + history into text prompts.
        content_parts: list[dict[str, str]] = [{"text": f"System instruction:\n{system}"}]
        for m in messages:
            role = m.get("role", "user")
            content = m.get("content", "")
            content_parts.append({"text": f"{role.upper()}:\n{content}"})

        payload = {"contents": [{"parts": content_parts}]}
        url = f"{self.base_url}/models/{self.model}:generateContent?key={self.api_key}"
        async with httpx.AsyncClient(timeout=self.timeout_s) as client:
            r = await client.post(url, json=payload)
            r.raise_for_status()
            data = r.json()
            candidates = data.get("candidates", [])
            if not candidates:
                raise ValueError("Gemini returned no candidates")
            parts = candidates[0].get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts).strip()
            if not text:
                raise ValueError("Gemini returned empty text")
            return text


@dataclass
class MockChatModel(ChatModel):
    async def complete(self, *, system: str, messages: list[dict[str, str]]) -> str:
        user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        # Deterministic response that uses no tools; intended for local smoke checks
        return (
            "Thought: I will answer directly without tools.\n"
            f"Final: (mock) You said: {user}"
        )


def default_model() -> ChatModel:
    provider = os.getenv("MODEL_PROVIDER", "auto").lower()
    openai_key = os.getenv("OPENAI_API_KEY")
    gemini_key = os.getenv("GEMINI_API_KEY")

    if provider == "gemini" and gemini_key:
        return GeminiChatModel(api_key=gemini_key, model=os.getenv("GEMINI_MODEL", "gemini-1.5-flash"))
    if provider == "openai" and openai_key:
        return OpenAIChatModel(api_key=openai_key, model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"))
    if provider == "mock":
        return MockChatModel()

    # auto priority: OpenAI -> Gemini -> Mock
    if openai_key:
        return OpenAIChatModel(api_key=openai_key, model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"))
    if gemini_key:
        return GeminiChatModel(api_key=gemini_key, model=os.getenv("GEMINI_MODEL", "gemini-1.5-flash"))
    return MockChatModel()

