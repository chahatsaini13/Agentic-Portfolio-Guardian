"""
Single entry point for every LLM call in the project.

LLM_PROVIDER=ollama (default) -> local Ollama server.
LLM_PROVIDER=api              -> any OpenAI-compatible API, set with
                                 LLM_API_BASE, LLM_API_KEY and LLM_MODEL.
"""

import os
import threading
import time

import requests
from dotenv import load_dotenv

load_dotenv()

OLLAMA_URL = "http://localhost:11434/api/generate"

_slots = {}
_slots_lock = threading.Lock()


def _slot(provider: str):
    """Limit LLM calls in flight, because parallel agents would otherwise hit
    free-tier rate limits or queue in Ollama until they time out."""
    default = 1 if provider == "ollama" else 2
    limit = max(1, int(os.environ.get("LLM_MAX_CONCURRENCY") or default))
    with _slots_lock:
        return _slots.setdefault((provider, limit), threading.BoundedSemaphore(limit))


def call_llm(prompt: str, json_mode: bool = False,
             temperature=None, num_predict=None) -> str:
    provider = os.environ.get("LLM_PROVIDER", "ollama").lower()

    if provider == "ollama":
        with _slot(provider):
            return _call_ollama(prompt, json_mode, temperature, num_predict)
    if provider == "api":
        with _slot(provider):
            return _call_api(prompt, json_mode, temperature, num_predict)
    raise ValueError(f"Unknown LLM_PROVIDER: {provider!r} (use 'ollama' or 'api')")


def _call_ollama(prompt, json_mode, temperature, num_predict) -> str:
    model = os.environ.get("OLLAMA_MODEL", "llama3.2")
    options = {}
    if temperature is not None:
        options["temperature"] = temperature
    if num_predict is not None:
        options["num_predict"] = num_predict

    body = {"model": model, "prompt": prompt, "stream": False, "options": options}
    if json_mode:
        body["format"] = "json"

    resp = requests.post(OLLAMA_URL, json=body, timeout=300)
    resp.raise_for_status()
    return resp.json()["response"]


def _call_api(prompt, json_mode, temperature, num_predict) -> str:
    missing = [n for n in ("LLM_API_BASE", "LLM_API_KEY", "LLM_MODEL") if not os.environ.get(n)]
    if missing:
        raise ValueError(f"LLM_PROVIDER=api needs: {', '.join(missing)}")

    body = {"model": os.environ["LLM_MODEL"], "messages": [{"role": "user", "content": prompt}]}
    if temperature is not None:
        body["temperature"] = temperature
    if num_predict is not None:
        body["max_tokens"] = num_predict
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    # optional, for reasoning models that would otherwise spend max_tokens on thinking
    if os.environ.get("LLM_REASONING_EFFORT"):
        body["reasoning_effort"] = os.environ["LLM_REASONING_EFFORT"]

    url = os.environ["LLM_API_BASE"].rstrip("/") + "/chat/completions"
    headers = {"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"}
    for attempt in range(3):
        resp = requests.post(url, json=body, headers=headers, timeout=120)
        if resp.status_code != 429 or attempt == 2:
            break
        # free tiers rate-limit quickly: wait as told, up to 30 s
        try:
            wait = float(resp.headers.get("retry-after", 5))
        except ValueError:
            wait = 5.0
        time.sleep(min(wait, 30))
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]
