"""One JSON call per question to any OpenAI-compatible server (hosted, vLLM, Ollama)."""
import json
import logging

import httpx

from .config import get_settings
from .structure import SHOTS, SYSTEM, read_json


def get_llm():
    """None when no LLM is configured; the rules then do the whole job."""
    return ask if get_settings().llm_base_url else None


def ask(text: str) -> dict:
    s = get_settings()
    messages = [{"role": "system", "content": SYSTEM}]
    for q, a in SHOTS:
        messages += [{"role": "user", "content": q}, {"role": "assistant", "content": json.dumps(a, ensure_ascii=False)}]
    body = {"model": s.llm_model, "messages": messages + [{"role": "user", "content": text}], "temperature": 0, "max_tokens": 1500}
    if s.llm_json_mode:
        body["response_format"] = {"type": "json_object"}
    try:
        r = httpx.post(s.llm_base_url.rstrip("/") + "/chat/completions", json=body, timeout=s.llm_timeout_s,
                       headers={"Authorization": f"Bearer {s.llm_api_key}"} if s.llm_api_key else {})
        r.raise_for_status()
        return read_json(r.json()["choices"][0]["message"]["content"] or "")
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as e:
        logging.getLogger("uvicorn.error").error("LLM call failed: %s", type(e).__name__)
        return {}
