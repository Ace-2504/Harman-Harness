"""Day 1 — Ace harness: the model provider.

Concept: this file is the single point of contact between the harness and
the Gemini API. Everything above it speaks a small, neutral message format
and never sees an HTTP detail; everything the network requires is assembled
here and here alone.

Design rules:
- The harness's neutral messages are translated to Gemini "wire" contents by
  _to_wire; nothing else in the codebase knows the wire shape.
- Gemini 3 requires that a functionCall's thoughtSignature be echoed back on
  the next turn. We store it on the tool call and replay it verbatim — losing
  the signature breaks the multi-turn tool round-trip.
- The network is treated as flaky by default: transient statuses and socket
  errors are retried with exponential backoff.
"""

import json
import os
import time
import urllib.error
import urllib.request

API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_MODEL = "gemini-3.1-pro-preview"


def api_key():
    """Return the Gemini API key, preferring ACE_API_KEY over GEMINI_API_KEY."""
    key = os.environ.get("ACE_API_KEY") or os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError(
            "No API key found. Set ACE_API_KEY or GEMINI_API_KEY in the environment."
        )
    return key


def _to_wire(messages):
    """Translate neutral messages into Gemini `contents` entries.

    user -> role "user" with a text part.
    assistant -> role "model": a text part when text is non-empty, followed by
        one functionCall part per tool call. The stored signature is echoed as
        thoughtSignature on that part (Gemini 3 requires this round-trip).
    tool -> role "user" with a functionResponse part carrying the result text.
    """
    contents = []
    for m in messages:
        role = m["role"]
        if role == "user":
            contents.append({"role": "user", "parts": [{"text": m["text"]}]})
        elif role == "assistant":
            parts = []
            if m.get("text"):
                parts.append({"text": m["text"]})
            for call in m.get("tool_calls", []):
                part = {"functionCall": {"name": call["name"], "args": call["args"]}}
                # Echo the signature back so Gemini can match the tool round-trip.
                if call.get("signature"):
                    part["thoughtSignature"] = call["signature"]
                parts.append(part)
            contents.append({"role": "model", "parts": parts})
        elif role == "tool":
            contents.append({
                "role": "user",
                "parts": [{"functionResponse": {
                    "name": m["name"],
                    "response": {"result": m["text"]},
                }}],
            })
    return contents


def complete(model, system, messages, tools):
    """Call Gemini once and return {"text", "tool_calls", "usage"}."""
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": _to_wire(messages),
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 65536},
    }
    if tools:
        body["tools"] = [{"functionDeclarations": [t["schema"] for t in tools]}]

    url = f"{API_ROOT}/{model}:generateContent?key={api_key()}"
    data = _post(url, body)

    text_parts = []
    tool_calls = []
    candidate = (data.get("candidates") or [{}])[0]
    for part in candidate.get("content", {}).get("parts", []):
        if "functionCall" in part:
            fc = part["functionCall"]
            tool_calls.append({
                "name": fc.get("name"),
                "args": fc.get("args", {}),
                "signature": part.get("thoughtSignature"),
            })
        elif "text" in part and not part.get("thought"):
            # Skip parts flagged as internal thoughts; keep visible text only.
            text_parts.append(part["text"])

    usage_meta = data.get("usageMetadata", {})
    return {
        "text": "".join(text_parts),
        "tool_calls": tool_calls,
        "usage": {
            "input": usage_meta.get("promptTokenCount", 0),
            "output": usage_meta.get("candidatesTokenCount", 0),
        },
    }


def _post(url, body, retries=5):
    """POST JSON with retry/backoff on transient failures."""
    payload = json.dumps(body).encode("utf-8")
    for attempt in range(retries):
        req = urllib.request.Request(
            url, data=payload, headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=600) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            # Retry the statuses that signal an overloaded or flaky backend.
            if e.code in (429, 500, 502, 503) and attempt < retries - 1:
                time.sleep(2 ** attempt * 2)
                continue
            detail = e.read().decode("utf-8", "replace")[:400]
            raise RuntimeError(f"HTTP {e.code}: {detail}")
        except (urllib.error.URLError, TimeoutError):
            if attempt < retries - 1:
                time.sleep(2 ** attempt * 2)
                continue
            raise
