"""
ollama_client.py — Thin wrapper around the Ollama HTTP API.
"""
from __future__ import annotations

import os
import json
import urllib.request
import urllib.error


def _base_url() -> str:
    # Dynamic env file written by the init container takes precedence
    env_file = os.environ.get("DYNAMIC_ENV_FILE", "/config/ollama-url.env")
    if os.path.exists(env_file):
        for line in open(env_file).read().splitlines():
            if line.startswith("OLLAMA_BASE_URL="):
                return line.split("=", 1)[1].strip()
    return os.environ.get("OLLAMA_BASE_URL", "http://host.docker.internal:11434")


def ask(prompt: str, model: str | None = None) -> str:
    """Send a prompt to Ollama and return the response text."""
    url = f"{_base_url()}/api/generate"
    model = model or os.environ.get("OLLAMA_MODEL", "llama3.2")
    payload = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode()

    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read())
            return data.get("response", "").strip()
    except urllib.error.URLError as e:
        return f"ERROR: Cannot reach Ollama at {_base_url()} — {e.reason}"
    except Exception as e:
        return f"ERROR: {e}"
