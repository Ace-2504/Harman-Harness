"""Day 4 — Ace harness: durable sessions and crash repair.

Concept: a session is an append-only JSONL log of the conversation, written one
message at a time so the transcript survives a hard kill. On reload, a process
that died mid-turn leaves two hazards: a half-written final line, and tool calls
whose results never got recorded. load() heals both, so the restored message
list always satisfies the provider's call/response pairing rule.

Design rules:
- Append-only and line-oriented: one json.dumps per message, so a crash can only
  ever damage the last line, never the ones before it.
- The torn tail is tolerated, not feared: an unparseable line ends the load and
  everything before it is kept.
"""

import json
import os
import time

SESSION_DIR = ".ace/sessions"


def _slugify(label):
    """Reduce a label to alphanumerics and dashes, clipped to 40 chars."""
    out = "".join(ch if ch.isalnum() else "-" for ch in label.lower())
    while "--" in out:
        out = out.replace("--", "-")
    return out.strip("-")[:40] or "session"


def new_session(workdir, label="session"):
    """Create the session directory and return a fresh timestamped log path."""
    directory = os.path.join(workdir, SESSION_DIR)
    os.makedirs(directory, exist_ok=True)
    name = f"{int(time.time())}-{_slugify(label)}.jsonl"
    return os.path.join(directory, name)


def append(path, message):
    """Append one message as a single JSON line."""
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(message, ensure_ascii=False) + "\n")


def load(path):
    """Parse the log line by line, stop at a torn tail, then repair and return."""
    messages = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                messages.append(json.loads(line))
            except json.JSONDecodeError:
                break  # a half-written final line: keep everything before it
    _repair(messages)
    return messages


def latest(workdir):
    """Return the newest .jsonl in the session dir, or None."""
    directory = os.path.join(workdir, SESSION_DIR)
    if not os.path.isdir(directory):
        return None
    logs = [os.path.join(directory, f) for f in os.listdir(directory)
            if f.endswith(".jsonl")]
    return max(logs, key=os.path.getmtime) if logs else None


def _repair(messages):
    """Give every dangling tool_call an interrupted-tool result, in place.

    A process killed after the model asked for tools but before they ran leaves
    an assistant message whose tool_calls outnumber the tool results that follow.
    Fill the gap so the call/response pairing rule holds again.
    """
    last = None
    for i in range(len(messages) - 1, -1, -1):
        if messages[i].get("role") == "assistant":
            last = i
            break
    if last is None:
        return
    calls = messages[last].get("tool_calls") or []
    answered = sum(1 for m in messages[last + 1:] if m.get("role") == "tool")
    for call in calls[answered:]:
        messages.append({"role": "tool", "name": call["name"],
                         "text": "Interrupted before this ran (process restarted)."})
