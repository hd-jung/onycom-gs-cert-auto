from __future__ import annotations

import json
import os
import re

import requests
from dotenv import load_dotenv


class ModelClient:
    def __init__(self) -> None:
        load_dotenv()
        self.base_url = os.getenv("LLM_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/")
        self.api_key = os.getenv("LLM_API_KEY", "ollama")
        self.model = os.getenv("LLM_MODEL", "qwen2.5:3b")
        self.timeout_seconds = int(os.getenv("LLM_TIMEOUT_SECONDS", "180"))

    def analyze_requirement(self, prompt: str) -> dict:
        payload = {
            "model": self.model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You review Korean software user manuals for GS certification. "
                        "Return strict JSON only. Base every conclusion only on the provided text."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
        }
        response = requests.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        return _extract_json(content)


def _extract_json(content: str) -> dict:
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", content, flags=re.DOTALL)
        if not match:
            raise ValueError(f"Model response is not valid JSON: {content}")
        return json.loads(match.group(0))
