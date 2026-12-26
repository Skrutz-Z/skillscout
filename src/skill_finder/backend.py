"""Optional language-model client (Anthropic Messages API, standard library only)."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

DEFAULT_MODEL = "claude-haiku-5-5"
API_URL = "https://api.anthropic.com/v1/messages"


class BackendError(RuntimeError):
    pass


class AnthropicBackend:
    def __init__(self, api_key: str, model: str = DEFAULT_MODEL, timeout: float = 60.0) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def complete(self, system: str, user: str) -> str:
        body = json.dumps(
            {
                "model": self.model,
                "max_tokens": 1024,
                "system": system,
                "messages": [{"role": "user", "content": user}],
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            API_URL,
            data=body,
            method="POST",
            headers={
                "content-type": "application/json",
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                payload = json.load(response)
        except urllib.error.HTTPError as exc:
            raise BackendError(f"API returned HTTP {exc.code}") from exc
        except urllib.error.URLError as exc:
            raise BackendError(f"could not reach the API: {exc.reason}") from exc
        return "".join(
            block.get("text", "")
            for block in payload.get("content", [])
            if block.get("type") == "text"
        ).strip()


def backend_from_env() -> AnthropicBackend | None:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None
    return AnthropicBackend(key, model=os.environ.get("SKILL_FINDER_MODEL", DEFAULT_MODEL))
