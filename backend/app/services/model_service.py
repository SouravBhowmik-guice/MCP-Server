"""Model proxy — talks to any OpenAI-compatible chat/completions endpoint.

Works with OpenAI, Azure OpenAI, Ollama, Groq, LM Studio etc. by overriding
MODEL_BASE_URL / MODEL_API_KEY / MODEL_NAME in the environment.
"""
import logging
import math
from dataclasses import dataclass, field
from typing import Any

import httpx

from ..config import settings

logger = logging.getLogger(__name__)


@dataclass
class ModelResult:
        text: str
        confidence: float = 0.5
        raw: dict[str, Any] = field(default_factory=dict)


class ModelProxy:
        def __init__(self):
                self.base_url = settings.MODEL_BASE_URL.rstrip("/")
                self.api_key = settings.MODEL_API_KEY
                self.model = settings.MODEL_NAME

        def _headers(self) -> dict:
                headers = {"Content-Type": "application/json"}
                if self.api_key:
                        headers["Authorization"] = f"Bearer {self.api_key}"
                return headers

        async def chat(self, messages: list[dict]) -> ModelResult:
                """Call the model. Returns text + confidence + raw payload."""
                url = f"{self.base_url}/chat/completions"
                body = {"model": self.model, "messages": messages, "temperature": 0.7}
                try:
                        async with httpx.AsyncClient(timeout=60.0) as client:
                                resp = await client.post(url, headers=self._headers(), json=body)
                                resp.raise_for_status()
                                data = resp.json()
                except Exception as exc:
                        logger.error("Model call failed: %s", exc)
                        raise RuntimeError(f"Model request failed: {exc}") from exc

                content = self._extract_text(data)
                confidence = self._extract_confidence(data)
                return ModelResult(text=content, confidence=confidence, raw=data)

        async def chat_stream(self, messages: list[dict]) -> "StreamResponse":
                """Ask the model to stream; returns an async iterator yielding
                text deltas. Commit the request first so the stream is already
                underway when the first delta is consumed — the caller drives it.
                """
                url = f"{self.base_url}/chat/completions"
                body = {
                        "model": self.model,
                        "messages": messages,
                        "temperature": 0.7,
                        "stream": True,
                }
                client = httpx.AsyncClient(timeout=120.0)
                try:
                        req = client.build_request("POST", url, headers=self._headers(), json=body)
                        resp = await client.send(req, stream=True)
                        resp.raise_for_status()
                except Exception as exc:
                        await client.aclose()
                        logger.error("Stream request failed: %s", exc)
                        raise RuntimeError(f"Model request failed: {exc}") from exc
                return StreamResponse(resp, client)

        @staticmethod
        def _extract_text(data: dict) -> str:
                choices = data.get("choices", [])
                if not choices:
                        return ""
                msg = choices[0].get("message", {})
                return msg.get("content") or ""

        @staticmethod
        def _extract_confidence(data: dict) -> float:
                """Heuristic confidence from token logprobs.

                OpenAI logprobs are negative: a token near -0.1 is very likely
                (high confidence), one near -5.0 is rare (low confidence).
                Confidence = exp(mean(logprob)) maps the average log-probability
                back to [0, 1]: high-confidence tokens → ~1.0, uncertain → ~0.0.
                Falls back to 0.5 (no signal) so HITL rules still apply.
                """
                try:
                        lp = data["choices"][0].get("logprobs") or {}
                        tokens = lp.get("content", [])
                        if not tokens:
                                return 0.5
                        avg_logprob = sum(t.get("logprob", 0) for t in tokens) / len(tokens)
                        confidence = float(math.exp(avg_logprob))
                        # Guard against degenerate inputs (e.g. logprob 0 → 1.0)
                        return round(min(1.0, max(0.0, confidence)), 3)
                except (KeyError, TypeError, ValueError, OverflowError):
                        return 0.5


model_proxy = ModelProxy()


def get_system_prompt() -> str:
        """Non-modifiable system prompt (per Dev rules §4)."""
        return settings.SYSTEM_PROMPT


class StreamResponse:
        """Wraps a streaming httpx.Response; yields text deltas as an async
        iterator and cleans up the connection on completion or error."""

        def __init__(self, resp, client):
                self._resp = resp
                self._client = client
                self._closed = False

        async def _aiter(self):
                """Yield raw content string chunks parsed from the SSE stream."""
                async for line in self._resp.aiter_lines():
                        if not line.startswith("data: "):
                                continue
                        payload = line[6:]
                        if payload.strip() == "[DONE]":
                                break
                        try:
                                import json
                                chunk = json.loads(payload)
                                delta = chunk.get("choices", [{}])[0].get("delta", {})
                                text = delta.get("content", "")
                                if text:
                                        yield text
                        except (ValueError, KeyError, IndexError):
                                continue

        async def collect(self) -> tuple[str, list[str]]:
                """Consume the entire stream; return (full_text, list_of_deltas)."""
                full, deltas = [], []
                async for delta in self._aiter():
                        full.append(delta)
                        deltas.append(delta)
                return "".join(full), deltas

        async def __aiter__(self):
                async for delta in self._aiter():
                        yield delta

        async def close(self):
                if not self._closed:
                        self._closed = True
                        await self._resp.aclose()
                        await self._client.aclose()


def _build_messages(query: str, contextual_context: str) -> list[dict]:
        system = get_system_prompt()
        user_block = contextual_context.strip()
        user_msg = query if not user_block else f"Context:\n{user_block}\n\nQuestion: {query}"
        return [
                {"role": "system", "content": system},
                {"role": "user", "content": user_msg},
        ]


async def complete(query: str, contextual_context: str) -> ModelResult:
        """Build the augmented prompt and call the model (non-streaming)."""
        return await model_proxy.chat(_build_messages(query, contextual_context))


async def complete_stream(query: str, contextual_context: str) -> StreamResponse:
        """Start a streaming model call; caller reads deltas via async for."""
        return await model_proxy.chat_stream(_build_messages(query, contextual_context))