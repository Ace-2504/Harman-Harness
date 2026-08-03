"""Day 2 experiment — find out what the agent actually costs.

Concept: the provider already hands back a usage block every turn; the loop
threw it away. Here we catch it. A small Tracker sums input/output tokens and
wall time across a run so every task can be priced. This file also runs the
"break-it" experiment (a tool_call with no tool_result) and the max_turns=1
stop-vs-status experiment.

Nothing here changes the reference harness beyond the loop's wrap-up event —
all instrumentation lives in on_event, the seam designed for exactly this.
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ace import loop, provider
from demos.day1_dice import RollDice, _load_env_local


class FlipCoin:
    """My own tool: flip `times` fair coins and report the sequence."""

    spec = {"schema": {
        "name": "flip_coin",
        "description": "Flip `times` fair coins",
        "parameters": {
            "type": "object",
            "properties": {"times": {"type": "string", "description": "How many coins"}},
            "required": ["times"],
        },
    }}

    def run(self, times):
        """Flip `times` coins and return the H/T sequence."""
        import random
        flips = ["H" if random.random() < 0.5 else "T" for _ in range(int(times))]
        return f"flips={flips}"


class Tracker:
    """Accumulate per-turn usage and print the running total for a run."""

    def __init__(self):
        self.turn = 0
        self.total_in = 0
        self.total_out = 0

    def on_event(self, kind, payload):
        """Print the usage block after every assistant turn."""
        if kind == "assistant":
            self.turn += 1
            usage = payload["usage"]
            self.total_in += usage["input"]
            self.total_out += usage["output"]
            print(f"  turn {self.turn}: in={usage['input']:>6}  "
                  f"out={usage['output']:>5}  "
                  f"running_total in/out = {self.total_in}/{self.total_out}")
        elif kind == "tool_end":
            print(f"    tool {payload['call']['name']} -> {payload['result']}")


def allow_all(call):
    return None


SYSTEM = "You are Ace, a helpful agent. Use tools when they help; keep answers short."
TOOLS = {"roll_dice": RollDice(), "flip_coin": FlipCoin()}


def run_task(label, task, max_turns=80):
    """Run one task, print its usage trace, and return a result row."""
    print(f"\n=== {label} ===\n  task: {task}")
    tracker = Tracker()
    messages = [{"role": "user", "text": task}]
    start = time.perf_counter()
    final = loop.run_loop(provider.DEFAULT_MODEL, SYSTEM, messages, TOOLS,
                          tracker.on_event, allow_all, max_turns=max_turns)
    wall = time.perf_counter() - start
    print(f"  final: {final[:200]}")
    print(f"  >> turns={tracker.turn} in={tracker.total_in} "
          f"out={tracker.total_out} wall={wall:.1f}s")
    return {"task": label, "turns": tracker.turn, "in": tracker.total_in,
            "out": tracker.total_out, "wall": wall}


def break_it():
    """Part 2: print the messages array each turn, then drop the tool_result."""
    print("\n\n########## PART 2: break-it (tool_call with no tool_result) ##########")
    messages = [{"role": "user", "text": "Roll 2 dice and tell me the total."}]

    # Turn 1: get the model's tool call and print the full array.
    reply = provider.complete(provider.DEFAULT_MODEL, SYSTEM, messages,
                              [t.spec for t in TOOLS.values()])
    messages.append({"role": "assistant", "text": reply["text"],
                     "tool_calls": reply["tool_calls"]})
    print("\n-- messages after turn 1 (assistant made a tool call) --")
    for m in messages:
        print("  ", m)

    # Now DO NOT append the tool result. Ask the API to continue anyway.
    print("\n-- calling the API again with the tool_result MISSING --")
    try:
        provider.complete(provider.DEFAULT_MODEL, SYSTEM, messages,
                          [t.spec for t in TOOLS.values()])
        print("  (no error raised — the API accepted the dangling tool call)")
    except Exception as e:
        print("  API ERROR TEXT:")
        print("  " + str(e))
        return str(e)
    return "(no error raised)"


def raw_stop_loop(model, system, messages, tools, on_event, before_tool):
    """A naive one-turn loop with NO wrap-up — it just stops at the budget."""
    reply = provider.complete(model, system, messages,
                              [t.spec for t in tools.values()])
    messages.append({"role": "assistant", "text": reply["text"],
                     "tool_calls": reply["tool_calls"]})
    on_event("assistant", reply)
    if not reply["tool_calls"]:
        return reply["text"]
    for call in reply["tool_calls"]:
        result = tools[call["name"]].run(**call["args"])
        messages.append({"role": "tool", "name": call["name"], "text": str(result)})
        on_event("tool_end", {"call": call, "result": result})
    # Budget gone. No wrap-up: hand back whatever text the model had (usually none).
    return reply["text"]


def max_turns_experiment():
    """Part 4: max_turns=1 as a raw stop, then as a graceful status."""
    task = "Roll 3 dice and tell me whether the total beats 10."

    print("\n\n########## PART 4a: max_turns=1, NO wrap-up (raw stop) ##########")
    t = Tracker()
    final = raw_stop_loop(provider.DEFAULT_MODEL, SYSTEM,
                          [{"role": "user", "text": task}], TOOLS, t.on_event, allow_all)
    print(f"  what the human sees: {final!r}")

    print("\n########## PART 4b: max_turns=1, WITH wrap-up (status) ##########")
    t = Tracker()
    final = loop.run_loop(provider.DEFAULT_MODEL, SYSTEM,
                          [{"role": "user", "text": task}], TOOLS,
                          t.on_event, allow_all, max_turns=1)
    print(f"  what the human sees: {final!r}")


def main():
    _load_env_local()

    print("########## PART 3: three tasks of different sizes ##########")
    rows = []
    rows.append(run_task("trivial", "Flip a coin once and tell me heads or tails."))
    rows.append(run_task(
        "medium",
        "Roll a single die (count 1), add it to a running total, and decide "
        "whether to roll again. Keep rolling one die at a time until the total "
        "is at least 12, then tell me how many rolls it took and the final total."))
    rows.append(run_task(
        "wander",
        "Using a single six-sided die (roll_dice with count 1), roll repeatedly "
        "until you roll a 7, then stop and report the value.",
        max_turns=6))

    err = break_it()
    max_turns_experiment()

    print("\n\n########## SUMMARY TABLE ##########")
    print("| task | turns | tokens in | tokens out | wall (s) |")
    print("|------|------:|----------:|-----------:|---------:|")
    for r in rows:
        print(f"| {r['task']} | {r['turns']} | {r['in']} | {r['out']} | {r['wall']:.1f} |")
    print("\nBREAK-IT ERROR TEXT >>>")
    print(err)


if __name__ == "__main__":
    main()
