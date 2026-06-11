from __future__ import annotations

import json
import os
import re

import requests
from dotenv import load_dotenv


class ModelClient:
    def __init__(self, model: str | None = None) -> None:
        load_dotenv()
        self.base_url = os.getenv("LLM_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/")
        self.api_key = os.getenv("LLM_API_KEY", "ollama")
        self.model = model or os.getenv("LLM_MODEL", "qwen2.5:7b")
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
                        "한국어 소프트웨어 사용자매뉴얼을 GS 인증 기준으로 검토합니다. "
                        "반드시 JSON만 반환하고, 응답의 모든 설명 문장과 문자열 값은 한국어로 작성하세요. "
                        "중국어, 영어, 일본어 문장을 섞지 마세요. "
                        "판단은 제공된 텍스트에만 근거하고 추측하지 마세요."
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


def list_available_models(base_url: str | None = None, api_key: str | None = None) -> list[str]:
    load_dotenv()
    resolved_base_url = (base_url or os.getenv("LLM_BASE_URL", "http://127.0.0.1:11434/v1")).rstrip("/")
    resolved_api_key = api_key or os.getenv("LLM_API_KEY", "ollama")
    timeout_seconds = int(os.getenv("LLM_TIMEOUT_SECONDS", "180"))

    try:
        response = requests.get(
            f"{resolved_base_url}/models",
            headers={
                "Authorization": f"Bearer {resolved_api_key}",
                "Content-Type": "application/json",
            },
            timeout=min(timeout_seconds, 15),
        )
        response.raise_for_status()
    except requests.RequestException:
        return []

    payload = response.json()
    models: list[str] = []
    for item in payload.get("data", []):
        name = item.get("id") or item.get("name") or item.get("model")
        if name:
            models.append(str(name))

    seen: set[str] = set()
    unique_models: list[str] = []
    for name in models:
        if name in seen:
            continue
        seen.add(name)
        unique_models.append(name)
    return unique_models


def _extract_json(content: str) -> dict:
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        repaired = _extract_loose_review_json(content)
        if repaired is not None:
            return repaired

        match = re.search(r"\{.*\}", content, flags=re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass

        raise ValueError(f"Model response is not valid JSON: {content}")


def _extract_loose_review_json(content: str) -> dict | None:
    status = _match_simple_field(content, "status")
    summary = _match_field_before_key(content, "summary", "page_references")
    page_references = _match_field_before_key(content, "page_references", "description")
    description = _match_field_before_key(content, "description", "evidence")
    evidence = _match_array_field(content, "evidence")

    if status is None and summary is None and page_references is None and description is None and evidence is None:
        return None

    return {
        "status": (status or "missing").strip(),
        "summary": (summary or "").strip(),
        "page_references": (page_references or "").strip(),
        "description": (description or "").strip(),
        "evidence": evidence or [],
    }


def _match_simple_field(content: str, key: str) -> str | None:
    match = re.search(rf'"{re.escape(key)}"\s*:\s*"([^"]*)"', content, flags=re.DOTALL)
    return match.group(1) if match else None


def _match_field_before_key(content: str, key: str, next_key: str) -> str | None:
    pattern = rf'"{re.escape(key)}"\s*:\s*"(?P<value>.*?)"\s*,\s*"{re.escape(next_key)}"\s*:'
    match = re.search(pattern, content, flags=re.DOTALL)
    if not match:
        return None
    return match.group("value")


def _match_array_field(content: str, key: str) -> list[str] | None:
    match = re.search(rf'"{re.escape(key)}"\s*:\s*\[(?P<value>.*?)\]', content, flags=re.DOTALL)
    if not match:
        return None

    raw_value = match.group("value")
    items = re.findall(r'"((?:[^"\\]|\\.)*)"', raw_value, flags=re.DOTALL)
    if items:
        return [_unescape_json_string(item) for item in items]

    cleaned_items = [piece.strip().strip(",") for piece in raw_value.splitlines() if piece.strip()]
    return [item.strip('"').strip() for item in cleaned_items if item.strip('"').strip()]


def _unescape_json_string(value: str) -> str:
    if "\\" not in value:
        return value
    return bytes(value, "utf-8").decode("unicode_escape")
