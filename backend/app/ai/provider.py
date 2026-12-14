import json
import logging
import re
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Type, TypeVar

import httpx
from pydantic import BaseModel

from app.config import get_settings

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


def _extract_json_block(raw_text: str) -> Dict[str, Any]:
    """Safely parse JSON from LLM output, handling markdown fences and stray text."""
    text = raw_text.strip()
    if not text:
        raise ValueError("Empty LLM response")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if fenced:
        try:
            return json.loads(fenced.group(1).strip())
        except json.JSONDecodeError:
            pass

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(text[start : end + 1])

    raise ValueError("Could not extract valid JSON object from response")


class AIProvider(ABC):
    provider_name: str = "base"

    @abstractmethod
    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: Optional[Type[T]] = None,
        retries: int = 2,
    ) -> Dict[str, Any]:
        """Generate structured JSON from prompts, validating against Pydantic schema if provided."""


class OllamaProvider(AIProvider):
    provider_name = "ollama"

    def __init__(self, base_url: str, model: str, timeout: float = 90.0):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: Optional[Type[T]] = None,
        retries: int = 2,
    ) -> Dict[str, Any]:
        last_err: Optional[Exception] = None
        for attempt in range(retries + 1):
            try:
                payload = {
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "format": "json",
                    "stream": False,
                    "options": {"temperature": 0.2},
                }
                with httpx.Client(timeout=self.timeout) as client:
                    resp = client.post(f"{self.base_url}/api/chat", json=payload)
                    resp.raise_for_status()
                    data = resp.json()
                content = data.get("message", {}).get("content", "")
                parsed = _extract_json_block(content)
                if schema is not None:
                    validated = schema.model_validate(parsed)
                    return validated.model_dump()
                return parsed
            except Exception as exc:
                last_err = exc
                logger.warning("Ollama attempt %d failed: %s", attempt + 1, exc)
        raise RuntimeError(f"Ollama generation failed after {retries + 1} attempts: {last_err}")


class OpenAIProvider(AIProvider):
    provider_name = "openai"

    def __init__(self, api_key: str, model: str, timeout: float = 60.0):
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: Optional[Type[T]] = None,
        retries: int = 2,
    ) -> Dict[str, Any]:
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured in environment variables.")
        last_err: Optional[Exception] = None
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        for attempt in range(retries + 1):
            try:
                payload = {
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.2,
                }
                with httpx.Client(timeout=self.timeout) as client:
                    resp = client.post(
                        "https://api.openai.com/v1/chat/completions",
                        headers=headers,
                        json=payload,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                content = data["choices"][0]["message"]["content"]
                parsed = _extract_json_block(content)
                if schema is not None:
                    validated = schema.model_validate(parsed)
                    return validated.model_dump()
                return parsed
            except Exception as exc:
                last_err = exc
                logger.warning("OpenAI attempt %d failed: %s", attempt + 1, exc)
        raise RuntimeError(f"OpenAI generation failed after {retries + 1} attempts: {last_err}")


class LocalSmartProvider(AIProvider):
    """Deterministic, 100% offline fallback provider used when Ollama/OpenAI are unavailable or disabled."""

    provider_name = "local_smart"

    def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: Optional[Type[T]] = None,
        retries: int = 0,
    ) -> Dict[str, Any]:
        # Services invoke specialized deterministic NLP/regex pipelines directly when provider is local_smart
        # or when LLM providers fail/are unreachable.
        return {"_mode": "local_smart"}


def test_ollama_connection(base_url: str) -> Dict[str, Any]:
    try:
        with httpx.Client(timeout=3.0) as client:
            resp = client.get(f"{base_url.rstrip('/')}/api/tags")
            resp.raise_for_status()
            models = [m.get("name") for m in resp.json().get("models", []) if m.get("name")]
            return {"connected": True, "models": models, "error": None}
    except Exception as exc:
        return {"connected": False, "models": [], "error": str(exc)}


def list_ollama_models(base_url: str) -> List[str]:
    info = test_ollama_connection(base_url)
    return info.get("models", [])


def get_ai_provider(ai_settings_row: Any = None) -> AIProvider:
    app_settings = get_settings()
    provider_type = getattr(ai_settings_row, "provider", None) or app_settings.DEFAULT_AI_PROVIDER
    ollama_url = getattr(ai_settings_row, "ollama_base_url", None) or app_settings.OLLAMA_BASE_URL
    ollama_model = getattr(ai_settings_row, "ollama_model", None) or app_settings.OLLAMA_MODEL
    openai_model = getattr(ai_settings_row, "openai_model", None) or app_settings.OPENAI_MODEL

    if provider_type == "openai" and app_settings.OPENAI_API_KEY:
        return OpenAIProvider(api_key=app_settings.OPENAI_API_KEY, model=openai_model)
    if provider_type == "ollama":
        return OllamaProvider(base_url=ollama_url, model=ollama_model)
    return LocalSmartProvider()
