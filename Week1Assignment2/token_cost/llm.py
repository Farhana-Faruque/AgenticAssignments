"""Minimal Ollama client."""
import json
import sys
import urllib.request

from .config import SYSTEM_PROMPT


def _request(host, path, body=None, timeout=900):
    req = urllib.request.Request(
        host + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    return urllib.request.urlopen(req, timeout=timeout)


def _get_json(host, path):
    with _request(host, path, timeout=10) as r:
        return json.load(r)


def version(host):
    return _get_json(host, "/api/version").get("version")


def ensure_model(host, model):
    """Exit if Ollama is unreachable; pull the model if it is missing."""
    try:
        names = {m["name"] for m in _get_json(host, "/api/tags")["models"]}
    except OSError as e:
        sys.exit(f"Cannot reach Ollama at {host} ({e}). Install/start it: https://ollama.com")
    if model in names or f"{model}:latest" in names:
        return
    print(f"Pulling {model} ...")
    shown = -1
    with _request(host, "/api/pull", {"model": model}, timeout=None) as r:
        for line in r:
            m = json.loads(line)
            if m.get("total"):
                pct = 10 * int(10 * m["completed"] / m["total"])
                if pct != shown:
                    shown = pct
                    print(f"  {pct}%")


def chat(host, model, prompt, options):
    """One non-streaming chat call. Returns Ollama's raw response."""
    body = {"model": model, "stream": False, "options": options,
            "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                         {"role": "user", "content": prompt}]}
    with _request(host, "/api/chat", body) as r:
        raw = json.load(r)
    if not raw.get("done") or raw.get("prompt_eval_count") is None or raw.get("eval_count") is None:
        raise RuntimeError(f"incomplete Ollama response: {str(raw)[:200]}")
    return raw
