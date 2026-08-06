"""Day 3 assignment 3 — teach Ace the project and the standards.

Scenarios:
  python demos/day3_assignment3.py mem              # fresh session answers from ACE.md
  python demos/day3_assignment3.py review-with       # code review WITH the skill
  python demos/day3_assignment3.py review-without     # code review WITHOUT the skill
  python demos/day3_assignment3.py compact           # force a fold and print its summary
  python demos/day3_assignment3.py agents            # fresh session answers from a parent AGENTS.md
"""

import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ace import context, memory, provider, skills
from ace.loop import run_loop
from ace.security import Policy
from ace.tools import core_tools, tool
from demos.day1_dice import _load_env_local

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EMBEDDED = r"C:/Users/harma/OneDrive/Desktop/python/projects/embeddedTokenizer"

# A small function with layered problems, for the code-review scenario.
BUGGY = (
    "def average(nums=[]):\n"
    "    total = 0\n"
    "    for i in range(len(nums) + 1):\n"
    "        total += nums[i]\n"
    "    return total / len(nums)\n"
)


def on_event(kind, payload):
    if kind == "assistant":
        for call in payload["tool_calls"]:
            print(f"[assistant] tool: {call['name']}({call['args']})")
        if payload["text"]:
            print(f"[assistant] {payload['text'][:400]}")
    elif kind == "tool_end":
        result = str(payload["result"])
        print(f"[tool] {payload['call']['name']} -> "
              f"{result if len(result) <= 160 else result[:160] + ' ...'}")


def allow_all(call):
    return None


def run_mem():
    """Verify (2): a fresh session answers a project question from ACE.md alone."""
    system = memory.build_system_prompt(EMBEDDED)
    q = ("What breaks if you clone this repo and run training right away, and why? "
         "Answer only from what you already know.")
    final = run_loop(provider.DEFAULT_MODEL, system, [{"role": "user", "text": q}],
                     {}, on_event, allow_all)
    print("\n[final] " + final)


def _review(with_skill):
    tag = "with" if with_skill else "without"
    workdir = os.path.join(tempfile.gettempdir(), f"ace_a3_review_{tag}")
    shutil.rmtree(workdir, ignore_errors=True)
    os.makedirs(workdir)
    with open(os.path.join(workdir, "average.py"), "w", encoding="utf-8") as f:
        f.write(BUGGY)
    if with_skill:  # the ONLY difference between the two runs
        shutil.copytree(os.path.join(REPO, "skills"), os.path.join(workdir, "skills"))

    tools = {t.name: t for t in core_tools(workdir)}

    @tool("Load a skill's full instructions by name.", name="the skill to load")
    def use_skill(name):
        return skills.read_skill(workdir, name)

    tools["use_skill"] = use_skill
    system = memory.build_system_prompt(workdir, extra=skills.catalog_prompt(workdir))
    task = "Review the code in average.py and report the problems you find."
    final = run_loop(provider.DEFAULT_MODEL, system, [{"role": "user", "text": task}],
                     tools, on_event, allow_all)
    print(f"\n===== REVIEW ({tag.upper()} skill) =====\n{final}")


def run_review_with():
    _review(True)


def run_review_without():
    _review(False)


def run_compact():
    """Verify (4): a low budget forces a fold; print the summary it wrote."""
    workdir = os.path.join(tempfile.gettempdir(), "ace_a3_compact")
    shutil.rmtree(workdir, ignore_errors=True)
    os.makedirs(workdir)
    tools = {t.name: t for t in core_tools(workdir)}
    budget = 600  # deliberately low, to force the fold into view

    def before_turn(messages):
        before = len(messages)
        new = context.compact(provider.DEFAULT_MODEL, messages, budget)
        if len(new) != before:
            print(f"\n*** COMPACTION FIRED: {before} -> {len(new)} messages ***")
            print("--- the summary it wrote about itself ---")
            print(new[0]["text"])
            print("--- end summary ---\n")
        return new

    task = ("Create six files a.txt, b.txt, c.txt, d.txt, e.txt, f.txt, each "
            "containing its own filename on five lines, one write_file at a time; "
            "read each back after writing it; then write SUMMARY.txt listing all "
            "six filenames.")
    system = memory.build_system_prompt(workdir)
    final = run_loop(provider.DEFAULT_MODEL, system, [{"role": "user", "text": task}],
                     tools, on_event, allow_all, before_turn=before_turn)
    print("\n[final]\n" + final)


def run_agents():
    """Verify (5): a fresh session answers from an AGENTS.md one directory up."""
    base = os.path.join(tempfile.gettempdir(), "ace_a3_agents")
    shutil.rmtree(base, ignore_errors=True)
    sub = os.path.join(base, "service")
    os.makedirs(sub)
    with open(os.path.join(base, "AGENTS.md"), "w", encoding="utf-8") as f:
        f.write("# Agent instructions\n\n"
                "The on-call rotation for this service is tracked in PagerDuty "
                "schedule 'ACE-PRIMARY'.\nDeploys are frozen on Fridays.\n")
    # Working directory is the subfolder; AGENTS.md lives one level up.
    system = memory.build_system_prompt(sub)
    q = ("What PagerDuty schedule tracks on-call for this service? "
         "Answer only from what you already know.")
    final = run_loop(provider.DEFAULT_MODEL, system, [{"role": "user", "text": q}],
                     {}, on_event, allow_all)
    print("\n[final] " + final)
    print(f"\n[proof] workdir was {sub}\n        AGENTS.md lived one level up in {base}")


def main():
    _load_env_local()
    which = sys.argv[1] if len(sys.argv) > 1 else "mem"
    {"mem": run_mem, "review-with": run_review_with,
     "review-without": run_review_without, "compact": run_compact,
     "agents": run_agents}[which]()


if __name__ == "__main__":
    main()
