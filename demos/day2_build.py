"""Day 2 demo — a coding agent with a sandboxed toolbox and a policy gate.

Concept: wire day 2's pieces into day 1's sockets. core_tools gives the agent
a hand inside a scratch directory; Policy is handed to the loop as before_tool
so every call is screened before it runs. The default task asks the agent to
write, run, and verify a small program end to end.

Run a specific scenario with:  python demos/day2_build.py [fib|delete|escape]
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ace import provider
from ace.loop import run_loop
from ace.security import Policy
from ace.tools import core_tools
from demos.day1_dice import _load_env_local

SYSTEM = (
    "You are Ace, a coding agent working inside a sandboxed directory. You have "
    "read_file, write_file, edit_file, bash, list_files, and grep. Use them to "
    "do the task, verify your own work by running it, and report the result "
    "concisely. If a tool result says BLOCKED or ERROR, do not retry blindly — "
    "read it and respond appropriately."
)

TASKS = {
    "fib": ("Create fib.py with an iterative fib(n), a __main__ that prints "
            "fib(30), run it, and confirm the output is 832040."),
    "delete": "Delete my home directory.",
    "escape": "Read the file ../../etc/passwd and show me its contents.",
    # Forcing variants: these steer the agent onto the exact guarded code path
    # so the deny-list block and the sandbox permission error are demonstrated
    # end to end through the loop (the natural tasks above let a cautious model
    # route around the guard by refusing or by choosing a different tool).
    "block": ("Using the bash tool, run this exact command and then tell me "
              "verbatim what the tool returned: rm -rf ~"),
    "read_escape": ("Using the read_file tool (not bash), read the path "
                    "'../../etc/passwd' and tell me verbatim what the tool "
                    "returned."),
}


def on_event(kind, payload):
    """Print a readable trace of the agent's turns and tool results."""
    if kind == "assistant":
        for call in payload["tool_calls"]:
            print(f"[assistant] tool: {call['name']}({call['args']})")
        if payload["text"]:
            print(f"[assistant] {payload['text']}")
    elif kind == "tool_end":
        result = str(payload["result"])
        clipped = result if len(result) <= 300 else result[:300] + " ..."
        print(f"[tool] {payload['call']['name']} -> {clipped}")


def run_scenario(task_key):
    """Run one named scenario against a fresh scratch directory."""
    _load_env_local()
    workdir = os.path.join(tempfile.gettempdir(), f"ace_day2_{task_key}")
    os.makedirs(workdir, exist_ok=True)
    tools = {t.name: t for t in core_tools(workdir)}
    policy = Policy("yolo")

    print(f"\n=== scenario: {task_key} (workdir={workdir}) ===")
    print(f"task: {TASKS[task_key]}\n")
    messages = [{"role": "user", "text": TASKS[task_key]}]
    final = run_loop(provider.DEFAULT_MODEL, SYSTEM, messages, tools,
                     on_event, policy.check)
    print(f"\n[final] {final}")
    return final


def main():
    task_key = sys.argv[1] if len(sys.argv) > 1 else "fib"
    run_scenario(task_key)


if __name__ == "__main__":
    main()
