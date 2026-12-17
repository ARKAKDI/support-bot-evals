"""Chat-completion client for OpenRouter (OpenAI-compatible API).

Uses only the standard library so the eval harness installs in seconds in CI.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
RETRY_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}


class ProviderError(RuntimeError):
    pass


@dataclass
class Completion:
    text: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float | None
    latency_s: float


class OpenRouterClient:
    def __init__(
        self,
        api_key: str | None = None,
        url: str = OPENROUTER_URL,
        timeout: float = 60.0,
        max_retries: int = 4,
        backoff_s: float = 2.0,
    ) -> None:
        self.api_key = api_key or os.environ.get("OPENROUTER_API_KEY", "")
        if not self.api_key:
            raise ProviderError("OPENROUTER_API_KEY is not set (see .env.example)")
        self.url = url
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_s = backoff_s

    def complete(
        self, model: str, messages: list[dict], temperature: float = 0.0, max_tokens: int = 400
    ) -> Completion:
        body = json.dumps(
            {
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
                # Ask OpenRouter to return the real cost of the call in USD.
                "usage": {"include": True},
            }
        ).encode()
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "X-Title": "support-bot-evals",
        }
        started = time.perf_counter()
        data = self._post_with_retries(body, headers)
        latency = time.perf_counter() - started

        try:
            text = data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(f"unexpected response: {str(data)[:300]}") from exc
        usage = data.get("usage") or {}
        return Completion(
            text=text.strip(),
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
            cost_usd=usage.get("cost"),
            latency_s=latency,
        )

    def _post_with_retries(self, body: bytes, headers: dict) -> dict:
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            req = urllib.request.Request(self.url, data=body, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    return json.loads(resp.read())
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code not in RETRY_STATUS or attempt == self.max_retries:
                    detail = exc.read().decode(errors="replace")[:300]
                    raise ProviderError(f"HTTP {exc.code}: {detail}") from exc
                wait = _retry_after(exc.headers.get("Retry-After")) or self.backoff_s * 2**attempt
            except (urllib.error.URLError, TimeoutError) as exc:
                last_error = exc
                if attempt == self.max_retries:
                    break
                wait = self.backoff_s * 2**attempt
            time.sleep(wait)
        raise ProviderError(f"request failed after {self.max_retries} retries: {last_error}")


def _retry_after(value: str | None) -> float | None:
    try:
        return max(0.0, float(value)) if value else None
    except ValueError:
        return None
