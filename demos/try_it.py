"""A terminal REPL for driving the Ace harness by hand — no GUI.

Type a task, watch Ace work, type another. This is a thin wrapper that wires the
full stack together: build_system_prompt (memory + AGENTS.md), core_tools, a
Policy, and compaction on the before_turn socket. It previews what day 4's real
`python -m ace` CLI will do.

Usage:
  python demos/try_it.py [workdir] [mode]
    workdir : directory Ace may act in (default: ./ace_workspace, created)
    mode    : read-only | safe | yolo   (default: yolo)

In `safe` mode every write/run asks you for a y/N approval in the terminal.
Type 'exit' (or Ctrl-D) to quit.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ace import context, memory, provider, skills
from ace.loop import run_loop
from ace.security import Policy
from ace.tools import core_tools, tool
from demos.day1_dice import _load_env_local

BUDGET = 8000  # compaction target in tokens


def approver(call, reason):
    """safe-mode gate: ask the human before a write/run runs."""
    print(f"\n  [approval needed] {call['name']}({call['args']})\n  reason: {reason}")
    return input("  allow this call? [y/N] ").strip().lower() in ("y", "yes")


def on_event(kind, payload):
    """Live transcript of what Ace is doing."""
    if kind == "assistant":
        for c in payload["tool_calls"]:
            print(f"  tool: {c['name']}({c['args']})")
        if payload["text"]:
            print(f"  {payload['text'][:400]}")
    elif kind == "tool_end":
        result = str(payload["result"])
        print(f"    -> {result if len(result) <= 200 else result[:200] + ' ...'}")


def main():
    _load_env_local()
    workdir = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else \
        os.path.join(os.getcwd(), "ace_workspace")
    mode = sys.argv[2] if len(sys.argv) > 2 else "yolo"
    os.makedirs(workdir, exist_ok=True)

    tools = {t.name: t for t in core_tools(workdir)}

    @tool("Load a skill's full instructions by name.", name="the skill to load")
    def use_skill(name):
        return skills.read_skill(workdir, name)

    tools["use_skill"] = use_skill
    policy = Policy(mode, approver=approver)

    def before_turn(messages):
        return context.compact(provider.DEFAULT_MODEL, messages, BUDGET)

    print(f"Ace REPL - workdir={workdir}  mode={mode}")
    print("Type a task and press Enter. 'exit' or Ctrl-D to quit.\n")
    # One persistent conversation: history accumulates across turns so the agent
    # remembers earlier prompts, answers, and tool results (before_turn compacts
    # it when it grows). Rebuilding this list each turn is what made the old REPL
    # forget everything the moment a prompt finished.
    messages = []
    while True:
        try:
            task = input("you> ").strip()
        except EOFError:
            break
        if task in ("exit", "quit", ""):
            break
        messages.append({"role": "user", "text": task})
        # Rebuild only the system prompt each turn so new ACE.md notes and skills
        # are picked up; the conversation itself carries over.
        system = memory.build_system_prompt(workdir, extra=skills.catalog_prompt(workdir))
        final = run_loop(provider.DEFAULT_MODEL, system, messages,
                         tools, on_event, policy.check, before_turn=before_turn)
        print(f"\nace> {final}\n")


if __name__ == "__main__":
    main()
