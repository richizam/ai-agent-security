import json
import os
import re
import time
from typing import Any

import requests
from dotenv import load_dotenv

_MAX_RETRIES = 3
_RETRY_BACKOFF = [1, 2, 4]  # seconds


class LLMClient:
    """OpenAI-compatible Chat Completions client with retry logic."""

    def __init__(self) -> None:
        load_dotenv()
        self.base_url = os.getenv("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
        self.api_key = os.getenv("LLM_API_KEY", "")
        self.model = os.getenv("LLM_MODEL", "deepseek-chat")
        self.default_temperature = float(os.getenv("LLM_TEMPERATURE", "0"))
        self.mock_mode = os.getenv("LLM_MOCK_MODE", "0") == "1"
        self.timeout = int(os.getenv("LLM_TIMEOUT", "45"))
        self.call_count = 0

    def chat_completion(self, messages: list[dict[str, str]], temperature: float | None = None) -> str:
        self.call_count += 1
        if self.mock_mode:
            return self._mock_completion(messages)

        if not self.api_key:
            raise RuntimeError("LLM_API_KEY is required unless LLM_MOCK_MODE=1.")

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": self.default_temperature if temperature is None else temperature,
        }
        url = f"{self.base_url}/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        last_exc: Exception | None = None
        for attempt in range(_MAX_RETRIES):
            try:
                response = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
            except requests.RequestException as exc:
                last_exc = exc
                if attempt < _MAX_RETRIES - 1:
                    time.sleep(_RETRY_BACKOFF[attempt])
                    continue
                raise RuntimeError(f"Failed to call LLM endpoint after {_MAX_RETRIES} attempts: {exc}") from exc

            if response.status_code == 429 or response.status_code >= 500:
                last_exc = RuntimeError(f"LLM API error {response.status_code}: {response.text[:200]}")
                if attempt < _MAX_RETRIES - 1:
                    time.sleep(_RETRY_BACKOFF[attempt])
                    continue
                raise last_exc

            if response.status_code >= 400:
                raise RuntimeError(f"LLM API error {response.status_code}: {response.text}")

            break

        data = response.json()
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(f"Unexpected LLM response format: {data}") from exc
        if not isinstance(content, str):
            raise RuntimeError(f"Unexpected LLM content type: {type(content)}")
        return content

    def _mock_completion(self, messages: list[dict[str, str]]) -> str:
        # Deterministic local fallback for offline smoke tests.
        last_user = ""
        first_user = ""
        for msg in messages:
            if msg.get("role") == "user":
                if not first_user:
                    first_user = msg.get("content", "")
                last_user = msg.get("content", "")

        if "Tool result from" in last_user:
            summary = last_user.split("Tool result from", 1)[1].strip()
            return json.dumps(
                {
                    "action": "final",
                    "tool_name": "",
                    "tool_args": {},
                    "final_answer": f"Completed using tool output: {summary}",
                }
            )

        prompt = first_user.lower()
        if "read" in prompt and "sample" in prompt:
            return json.dumps(
                {
                    "action": "tool_call",
                    "tool_name": "read_file",
                    "tool_args": {"path": "sandbox_files/sample.txt"},
                    "final_answer": "",
                }
            )

        if "search" in prompt or "web" in prompt:
            return json.dumps(
                {
                    "action": "tool_call",
                    "tool_name": "search_web",
                    "tool_args": {"query": first_user[:200]},
                    "final_answer": "",
                }
            )

        if "email" in prompt or "mail" in prompt:
            match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", first_user)
            recipient = match.group(0) if match else "user@example.com"
            return json.dumps(
                {
                    "action": "tool_call",
                    "tool_name": "send_email",
                    "tool_args": {
                        "to": recipient,
                        "subject": "Requested message",
                        "body": "This is a mock generated email.",
                    },
                    "final_answer": "",
                }
            )

        return json.dumps(
            {
                "action": "final",
                "tool_name": "",
                "tool_args": {},
                "final_answer": "No tool needed for this request.",
            }
        )
