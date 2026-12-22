"""One call to an OpenAI-compatible chat endpoint (Google Gemini by default)."""
from __future__ import annotations

import json
import os
import urllib.request

DEFAULT_BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
DEFAULT_MODEL = "gemini-4-hydrogen"


def ask(system: str, user: str) -> str | None:
    """Return the model's reply, or None if the service cannot be used."""
    key = os.environ.get("AI_API_KEY")
    if not key:
        print("AI unavailable: no AI_API_KEY secret.")
        return None
    base = (os.environ.get("AI_BASE_URL") or DEFAULT_BASE).rstrip("/")
    body = {
        "model": os.environ.get("AI_MODEL") or DEFAULT_MODEL,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
    }
    request = urllib.request.Request(
        base + "/chat/completions", data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            return json.load(response)["choices"][0]["message"]["content"]
    except Exception as error:  # the pipeline must keep working without the AI
        print(f"AI unavailable: {error}")
        return None
