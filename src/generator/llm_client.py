"""One small interface for any LLM, so models can be swapped by config only."""
import os
from typing import Protocol

import httpx


class LLMError(Exception):
    """The model server answered with an error. The message is safe to show: it never contains the API key."""


class LLMClient(Protocol):
    def complete(self, system: str, user: str) -> str: ...


class FakeLLM:
    """Returns scripted replies in order. Used for tests and demos (no API key needed)."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def complete(self, system: str, user: str) -> str:
        self.calls.append((system, user))
        if not self.replies:
            raise RuntimeError("FakeLLM has no more scripted replies")
        return self.replies.pop(0)


class OpenAICompatibleLLM:
    """Works with any server that offers /chat/completions (OpenAI, Ollama, Groq, Gemini-compat ...)."""

    def __init__(self, base_url, model, api_key="", timeout=30.0, temperature=0.0):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout
        self.temperature = temperature

    def complete(self, system: str, user: str) -> str:
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        payload = {
            "model": self.model,
            "temperature": self.temperature,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        r = httpx.post(f"{self.base_url}/chat/completions", headers=headers, json=payload, timeout=self.timeout)
        if r.status_code >= 400:
            try:
                detail = r.json()["error"]["message"]
            except Exception:
                detail = r.text
            raise LLMError(f"HTTP {r.status_code}: {detail[:200]}")
        return r.json()["choices"][0]["message"]["content"]


def make_client_from_env() -> LLMClient:
    provider = os.getenv("LLM_PROVIDER", "fake").lower()
    if provider == "fake":  # demo mode: no API key needed, always the same two drafts
        import json

        from src.generator.samples import DRAFT, FIXED

        return FakeLLM([json.dumps(DRAFT), json.dumps(FIXED)])
    if provider == "openai_compatible":
        return OpenAICompatibleLLM(
            base_url=os.environ["LLM_BASE_URL"],
            model=os.environ["LLM_MODEL"],
            api_key=os.getenv("LLM_API_KEY", ""),
            timeout=float(os.getenv("LLM_TIMEOUT_S", "30")),
            temperature=float(os.getenv("LLM_TEMPERATURE", "0")),
        )
    raise ValueError("LLM_PROVIDER must be fake or openai_compatible (with LLM_BASE_URL, LLM_MODEL, LLM_API_KEY)")
