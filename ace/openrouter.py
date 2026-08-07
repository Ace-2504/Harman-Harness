"""OpenRouter provider — the second implementation of the provider contract.

Day 1 promised that swapping providers means rewriting one file. This is that
file: the same complete() contract as provider.py, speaking the OpenAI-compatible
wire format OpenRouter serves for hundreds of models. Standard library only.

Everything above the provider (loop, tools, context compaction, sub-agents,
sessions) calls provider.complete and never learns which vendor answered — so
selecting OpenRouter is one line elsewhere: provider.complete = openrouter.complete.

Design rules:
- Same return shape as provider.complete: {"text", "tool_calls", "usage"}.
- The neutral format stores no tool_call_id (ordering was enough for Gemini); the
  OpenAI format demands one, so ids are assigned positionally in _to_wire.
- Always stream, purely so long compositions are visible (see on_progress); the
  harness still waits for the whole reply before acting.
"""

import json
import os
import time
import urllib.error
import urllib.request

API_ROOT = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "nvidia/nemotron-3-super-120b-a12b:free"

_KEY = {"value": None}

# Optional live-progress hook, set by the app layer. Called with
# {"kind": "text"|"tool", "name": str|None, "bytes": int, "text": str|None} as the
# response streams in, so a model spending 90s writing a large write_file call is
# not mistaken for a hang.
on_progress = None

# Optional cancel hook, set by the app layer: a callable returning True to abort a
# stream mid-request (a Stop button that stops the in-flight call, not just the
# next turn). When it fires, _stream raises Cancelled.
cancel_check = None


class Cancelled(Exception):
    """Raised inside a stream when cancel_check() asks to abort the request."""


def set_key(key):
    """Store the OpenRouter key (bearer-sent on every request)."""
    _KEY["value"] = key


def _key():
    key = _KEY["value"] or os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError("No OpenRouter API key. Call set_key() or set OPENROUTER_API_KEY.")
    return key


def _headers(key, stream=False):
    h = {"Authorization": f"Bearer {key}", "Content-Type": "application/json",
         "HTTP-Referer": "https://github.com/Ace-2504/ace-harness", "X-Title": "Ace"}
    if stream:
        h["Accept"] = "text/event-stream"
    return h


def _to_wire(system, messages):
    """Neutral messages -> OpenAI chat format.

    The OpenAI format demands a tool_call_id per result. The neutral format orders
    results directly after their assistant turn, so ids are assigned positionally
    from the preceding assistant's calls.
    """
    wire = [{"role": "system", "content": system}]
    pending_ids = []
    for m in messages:
        if m["role"] == "user":
            wire.append({"role": "user", "content": m["text"]})
            pending_ids = []
        elif m["role"] == "assistant":
            entry = {"role": "assistant", "content": m.get("text") or None}
            calls = m.get("tool_calls") or []
            if calls:
                entry["tool_calls"] = []
                pending_ids = []
                for i, call in enumerate(calls):
                    call_id = call.get("id") or f"call_{len(wire)}_{i}"
                    pending_ids.append(call_id)
                    entry["tool_calls"].append({
                        "id": call_id, "type": "function",
                        "function": {"name": call["name"],
                                     "arguments": json.dumps(call["args"])}})
            wire.append(entry)
        elif m["role"] == "tool":
            call_id = pending_ids.pop(0) if pending_ids else "call_unknown"
            wire.append({"role": "tool", "tool_call_id": call_id, "content": m["text"]})
    return wire


def complete(model, system, messages, tools):
    """One model call via OpenRouter. Same contract as provider.complete."""
    body = {"model": model, "messages": _to_wire(system, messages),
            "stream": True, "stream_options": {"include_usage": True}}
    if tools:
        body["tools"] = [{"type": "function", "function": t["schema"]} for t in tools]

    text, calls, usage = _stream(body, _key())

    tool_calls = []
    for call in calls:
        # Arguments arrive as a JSON string; a parse failure degrades to {}.
        try:
            args = json.loads(call["arguments"] or "{}")
        except json.JSONDecodeError:
            args = {}
        tool_calls.append({"name": call["name"], "args": args,
                           "signature": None, "id": call.get("id")})
    return {"text": text, "tool_calls": tool_calls,
            "usage": {"input": usage.get("prompt_tokens", 0),
                      "output": usage.get("completion_tokens", 0)}}


def _stream(body, key, retries=5):
    """Read the SSE stream, accumulating text, tool calls, and usage.

    text and calls are reset inside the attempt loop on purpose: a stream that
    dies halfway is discarded and the whole call restarts, never half-applied.
    """
    payload = json.dumps(body).encode("utf-8")
    for attempt in range(retries):
        text, calls, usage = "", {}, {}
        req = urllib.request.Request(f"{API_ROOT}/chat/completions", data=payload,
                                     headers=_headers(key, stream=True))
        try:
            with urllib.request.urlopen(req, timeout=600) as resp:
                for raw in resp:
                    # Abort the in-flight request the instant Stop is pressed.
                    if cancel_check and cancel_check():
                        raise Cancelled()
                    line = raw.decode("utf-8", "replace").strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    if chunk.get("usage"):
                        usage = chunk["usage"]
                    for choice in chunk.get("choices") or []:
                        delta = choice.get("delta") or {}
                        if delta.get("content"):
                            text += delta["content"]
                            _progress("text", None, len(delta["content"]), delta["content"])
                        for tc in delta.get("tool_calls") or []:
                            slot = calls.setdefault(tc.get("index", 0),
                                                    {"id": None, "name": "", "arguments": ""})
                            if tc.get("id"):
                                slot["id"] = tc["id"]
                            fn = tc.get("function") or {}
                            if fn.get("name"):
                                slot["name"] = fn["name"]
                            if fn.get("arguments"):
                                slot["arguments"] += fn["arguments"]
                                _progress("tool", slot["name"] or None, len(fn["arguments"]))
            ordered = [calls[i] for i in sorted(calls)]
            return text, ordered, usage
        except urllib.error.HTTPError as e:
            # OpenRouter adds 408 (request timeout) to the transient set.
            if e.code in (408, 429, 500, 502, 503) and attempt < retries - 1:
                time.sleep(2 ** attempt * 2)
                continue
            raise RuntimeError(f"OpenRouter call failed HTTP {e.code}: "
                               f"{e.read().decode('utf-8', 'replace')[:400]}")
        except (urllib.error.URLError, TimeoutError):
            if attempt < retries - 1:
                time.sleep(2 ** attempt * 2)
                continue
            raise


def _progress(kind, name, nbytes, text=None):
    if on_progress:
        on_progress({"kind": kind, "name": name, "bytes": nbytes, "text": text})


def _post(path, body, key, retries=5, timeout=600):
    """Non-streaming POST for the helpers; raises if the 200 body carries an error."""
    payload = json.dumps(body).encode("utf-8")
    for attempt in range(retries):
        req = urllib.request.Request(f"{API_ROOT}{path}", data=payload, headers=_headers(key))
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if isinstance(data, dict) and data.get("error"):
                raise RuntimeError(f"OpenRouter error: {str(data['error'])[:300]}")
            return data
        except urllib.error.HTTPError as e:
            if e.code in (408, 429, 500, 502, 503) and attempt < retries - 1:
                time.sleep(2 ** attempt * 2)
                continue
            raise RuntimeError(f"OpenRouter call failed HTTP {e.code}: "
                               f"{e.read().decode('utf-8', 'replace')[:400]}")
        except (urllib.error.URLError, TimeoutError):
            if attempt < retries - 1:
                time.sleep(2 ** attempt * 2)
                continue
            raise


def list_models(key, timeout=60):
    """Fetch OpenRouter's model catalogue (the data list)."""
    req = urllib.request.Request(f"{API_ROOT}/models", headers=_headers(key))
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8")).get("data", [])


def validate_key(key, model=DEFAULT_MODEL):
    """Make a tiny real call; return True if the key/model answered. Never raises."""
    try:
        data = _post("/chat/completions",
                     {"model": model, "max_tokens": 400,
                      "messages": [{"role": "user", "content": "Reply with the word ok."}]},
                     key, retries=2, timeout=60)
        return bool(data.get("choices"))
    except Exception:
        return False
