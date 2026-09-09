"""Model proxy — talks to any OpenAI-compatible chat/completions endpoint.

Works with OpenAI, Azure OpenAI, Ollama, Groq, LM Studio etc. by overriding
MODEL_BASE_URL / MODEL_API_KEY / MODEL_NAME in the environment.
"""
import logging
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

        @staticmethod
        def _extract_text(data: dict) -> str:
                choices = data.get("choices", [])
                if not choices:
                        return ""
                msg = choices[0].get("message", {})
                return msg.get("content") or ""

        @staticmethod
        def _extract_confidence(data: dict) -> float:
                """Heuristic confidence: higher when logprobs present & stable.
                Falls back to 0.5 (no signal) so HITL rules still apply."""
                try:
                        lp = data["choices"][0].get("logprobs") or {}
                        tokens = lp.get("content", [])
                        if tokens:
                                probs = [abs(t.get("logprob", 0)) for t in tokens]
                                return round(float(sum(probs) / len(probs)), 3)
                except (KeyError, TypeError, ValueError):
                        return 0.5
                return 0.5


model_proxy = ModelProxy()


def get_system_prompt() -> str:
        """Non-modifiable system prompt (per Dev rules §4)."""
        return settings.SYSTEM_PROMPT


async def complete(query: str, contextual_context: str) -> ModelResult:
        """Build the augmented prompt and call the model."""
        system = get_system_prompt()
        user_block = contextual_context.strip()
        user_msg = query if not user_block else f"Context:\n{user_block}\n\nQuestion: {query}"
        messages = [
                {"role": "system", "content": system},
                {"role": "user", "content": user_msg},
        ]
        return await model_proxy.chat(messages)