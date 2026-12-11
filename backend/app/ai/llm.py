"""Minimal OpenAI-compatible chat client (OpenAI, Azure OpenAI, Ollama, vLLM, LM Studio...).

Kept dependency-free (httpx) so the core app runs without any LLM at all.
Swap in LangGraph/LangChain here if you want multi-step agent graphs.
"""

import json
import logging

import httpx

from app.config import get_settings

log = logging.getLogger(__name__)


class LLMUnavailable(RuntimeError):
    pass


def llm_enabled() -> bool:
    return bool(get_settings().llm_api_key)


def chat(messages: list[dict], tools: list[dict] | None = None, temperature: float = 0.1) -> dict:
    s = get_settings()
    if not s.llm_api_key:
        raise LLMUnavailable("LLM_API_KEY is not set")
    payload: dict = {"model": s.llm_model, "messages": messages, "temperature": temperature}
    if tools:
        payload["tools"] = tools
    try:
        r = httpx.post(f"{s.llm_base_url.rstrip('/')}/chat/completions", json=payload,
                       headers={"Authorization": f"Bearer {s.llm_api_key}"}, timeout=s.llm_timeout_seconds)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]
    except (httpx.HTTPError, KeyError, json.JSONDecodeError) as exc:
        log.warning("LLM call failed: %s", exc)
        raise LLMUnavailable(str(exc)) from exc


def rewrite(system: str, content: str) -> str | None:
    """Best-effort prose rewrite; returns None if the LLM is off or fails."""
    if not llm_enabled():
        return None
    try:
        return chat([{"role": "system", "content": system}, {"role": "user", "content": content}],
                    temperature=0.3).get("content")
    except LLMUnavailable:
        return None
