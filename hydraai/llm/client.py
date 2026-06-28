"""MiMo-v2.5-pro API client using OpenAI-compatible interface."""

import json
from typing import List, Dict, Any, Optional

import httpx

from hydraai.config import settings


class MiMoClient:
    """Client for MiMo LLM API (OpenAI-compatible)."""

    def __init__(self):
        self.api_base = settings.mimo_api_base
        self.api_key = settings.mimo_api_key
        self.model = settings.mimo_model

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 4096,
        response_format: Optional[str] = None,
    ) -> str:
        """Send a chat completion request and return the response text."""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format:
            payload["response_format"] = {"type": response_format}

        resp = httpx.post(
            f"{self.api_base}/chat/completions",
            json=payload,
            headers=headers,
            timeout=120,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]

    def chat_json(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_tokens: int = 4096,
    ) -> Dict[str, Any]:
        """Send a chat request expecting JSON output, parse and return."""
        raw = self.chat(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        # Strip markdown code blocks if present
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[1] if "\n" in raw else raw[3:]
            if raw.endswith("```"):
                raw = raw[:-3]
            raw = raw.strip()
        return json.loads(raw)
