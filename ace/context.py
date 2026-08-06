"""Day 3 — Ace harness: the context engine.

Concept: a long agent run grows an unbounded transcript, and every turn re-sends
all of it. compact() is the release valve: when the history outgrows a budget,
the old turns are folded into one dense summary and only the recent slice is kept
verbatim. It plugs into the loop's before_turn socket, so the loop itself never
learns that history was rewritten.

Design rules:
- Cheap and conservative: a run under budget, or barely longer than the recent
  slice, is returned untouched — compaction costs a model call, so we skip it.
- The kept slice must be a valid conversation start. A tool result whose matching
  tool call was just summarized away is orphaned, so leading tool messages are
  dropped before returning.
"""

from . import provider

CHARS_PER_TOKEN = 4
KEEP_RECENT = 6
CLIP = 500  # per-message character clip when rendering the old transcript

# Day-3 assignment 3 finding: the original instruction let the summary collapse
# read-backs into an unverified "verified" claim, dropping the concrete evidence.
# The clause on verification results is the fix that keeps that detail.
_SYSTEM = ("You compress agent transcripts. Preserve: the original task, every "
           "file created or edited and its purpose, key decisions, unresolved "
           "errors, the concrete result of any verification step (exact line "
           "counts, values, or command output — not merely that it was checked), "
           "and what remains to be done. Be dense and factual.")


def estimate_tokens(messages):
    """Rough token count: total characters over the messages, divided by 4."""
    return sum(len(str(m)) for m in messages) // CHARS_PER_TOKEN


def _render(messages):
    """Render old messages into a plain transcript for the summarizer."""
    lines = []
    for m in messages:
        text = (m.get("text") or "").strip()
        if len(text) > CLIP:
            text = text[:CLIP] + "…"
        if m["role"] == "tool":
            lines.append(f"[tool:{m.get('name')}] {text}")
        elif m["role"] == "assistant":
            piece = f"[assistant] {text}" if text else "[assistant]"
            calls = m.get("tool_calls") or []
            if calls:
                piece += " (called: " + ", ".join(c["name"] for c in calls) + ")"
            lines.append(piece)
        else:
            lines.append(f"[user] {text}")
    return "\n".join(lines)


def compact(model, messages, budget_tokens):
    """Fold old history into a summary when the transcript exceeds the budget."""
    # Nothing to gain: already small, or barely longer than the kept slice.
    if estimate_tokens(messages) <= budget_tokens or len(messages) <= KEEP_RECENT + 1:
        return messages

    old, recent = messages[:-KEEP_RECENT], messages[-KEEP_RECENT:]
    summary = provider.complete(model, _SYSTEM,
                                [{"role": "user", "text": _render(old)}], [])["text"]

    # Do not open the kept slice with a tool result whose call is now summarized.
    while recent and recent[0]["role"] == "tool":
        recent = recent[1:]

    header = {"role": "user", "text": "[Conversation so far, compacted]\n" + summary}
    return [header] + recent
