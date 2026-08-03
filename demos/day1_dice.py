"""Day 1 demo — a hand-written tool driving the Ace loop.

Concept: prove the whole round-trip end to end. The model must call the
roll_dice tool, read the concrete result back, and answer in plain text. This
demo hand-builds a tool object (no framework yet) so the shape a Tool must
have — a .spec and a .run — is visible in the simplest possible form.
"""

import os
import random
import sys

# Make the repo root importable so `from ace import ...` works when this file
# is run directly as demos/day1_dice.py.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ace import loop, provider


def _load_env_local():
    """Load KEY=VALUE lines from .env.local so the demo runs standalone."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(root, ".env.local")
    if not os.path.exists(path):
        return
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


class RollDice:
    """A minimal tool: roll `count` six-sided dice and report the outcome."""

    spec = {"schema": {
        "name": "roll_dice",
        "description": "Roll count six-sided dice",
        "parameters": {
            "type": "object",
            "properties": {
                "count": {"type": "string", "description": "How many dice"},
            },
            "required": ["count"],
        },
    }}

    def run(self, count):
        """Roll `count` dice and return the individual rolls and their total."""
        rolls = [random.randint(1, 6) for _ in range(int(count))]
        return f"rolls={rolls} total={sum(rolls)}"


def on_event(kind, payload):
    """Print a readable trace of each loop event."""
    if kind == "assistant":
        if payload["tool_calls"]:
            for call in payload["tool_calls"]:
                print(f"[assistant] tool call: {call['name']}({call['args']})")
        if payload["text"]:
            print(f"[assistant] {payload['text']}")
    elif kind == "tool_end":
        print(f"[tool] {payload['call']['name']} -> {payload['result']}")


def allow_all(call):
    """before_tool hook that permits every call."""
    return None


def main():
    _load_env_local()
    tools = {"roll_dice": RollDice()}
    messages = [{
        "role": "user",
        "text": "Roll 3 dice and tell me whether the total beats 10",
    }]
    final = loop.run_loop(
        provider.DEFAULT_MODEL,
        "You are Ace, a helpful agent. Use tools when they help.",
        messages,
        tools,
        on_event,
        allow_all,
    )
    print(f"\n[final] {final}")


if __name__ == "__main__":
    main()
