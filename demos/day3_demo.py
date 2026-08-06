"""Day 3 demo — context compaction, durable memory, and skills.

Three scenarios wire day 3's pieces into the day-1 loop:

  python demos/day3_demo.py compact     # long task; before_turn compacts mid-run
  python demos/day3_demo.py mem-write    # remember a fact into ACE.md
  python demos/day3_demo.py mem-read     # fresh convo answers it from the prompt
  python demos/day3_demo.py skill        # a skill changes voice, zero code changes

mem-write then mem-read share one directory on purpose: the point is that a fact
learned in one conversation survives into a completely separate one.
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
MEM_DIR = os.path.join(tempfile.gettempdir(), "ace_day3_mem")
FACT = "The project mascot is a llama named Kevin."


def on_event(kind, payload):
    """Compact transcript printer."""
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


def run_compact():
    """Verify (1): a long run whose history is compacted mid-flight."""
    workdir = os.path.join(tempfile.gettempdir(), "ace_day3_compact")
    shutil.rmtree(workdir, ignore_errors=True)
    os.makedirs(workdir)
    tools = {t.name: t for t in core_tools(workdir)}
    budget = 1500

    # before_turn = compaction; wrap it to announce when it actually fires.
    def before_turn(messages):
        before = len(messages)
        new = context.compact(provider.DEFAULT_MODEL, messages, budget)
        if len(new) != before:
            print(f"    *** compaction fired: {before} -> {len(new)} messages "
                  f"(~{context.estimate_tokens(new)} tokens kept) ***")
        return new

    task = ("Create five files one.txt through five.txt, each with 20 lines of "
            "the word ping, one write_file at a time with a read back after each; "
            "then MANIFEST.md listing each file and its line count verified with "
            "wc -l.")
    system = memory.build_system_prompt(workdir)
    final = run_loop(provider.DEFAULT_MODEL, system, [{"role": "user", "text": task}],
                     tools, on_event, allow_all, before_turn=before_turn)
    print("\n[final]\n" + final)
    print("\n[MANIFEST.md on disk]")
    manifest = os.path.join(workdir, "MANIFEST.md")
    print(open(manifest, encoding="utf-8").read() if os.path.exists(manifest)
          else "(no MANIFEST.md written)")


def run_mem_write():
    """Verify (2a): store a fact, in isolation from any later conversation."""
    shutil.rmtree(MEM_DIR, ignore_errors=True)
    os.makedirs(MEM_DIR)
    print(memory.remember(MEM_DIR, FACT))
    print("ACE.md now contains:\n" + open(os.path.join(MEM_DIR, "ACE.md")).read())


def run_mem_read():
    """Verify (2b): a fresh conversation answers from the system prompt alone."""
    # No tools on purpose: the agent cannot read files, so a correct answer can
    # only have come from the project memory baked into the system prompt.
    system = memory.build_system_prompt(MEM_DIR)
    final = run_loop(provider.DEFAULT_MODEL, system,
                     [{"role": "user", "text": "What is the project mascot's name?"}],
                     {}, on_event, allow_all)
    print("\n[final] " + final)


def run_skill():
    """Verify (3): a skill flips the voice of a writing task, zero code changes."""
    workdir = os.path.join(tempfile.gettempdir(), "ace_day3_skill")
    shutil.rmtree(workdir, ignore_errors=True)
    os.makedirs(workdir)
    # Copy the committed skill into the sandbox so it is discoverable there.
    shutil.copytree(os.path.join(REPO, "skills"), os.path.join(workdir, "skills"))

    workdir_tools = {t.name: t for t in core_tools(workdir)}

    @tool("Load a skill's full instructions by name.", name="the skill to load")
    def use_skill(name):
        return skills.read_skill(workdir, name)

    workdir_tools["use_skill"] = use_skill

    system = memory.build_system_prompt(workdir, extra=skills.catalog_prompt(workdir))
    task = ("Write a two-sentence welcome message for new users of our app. "
            "Apply the brand-voice skill.")
    final = run_loop(provider.DEFAULT_MODEL, system, [{"role": "user", "text": task}],
                     workdir_tools, on_event, allow_all)
    print("\n[final]\n" + final)


def main():
    _load_env_local()
    which = sys.argv[1] if len(sys.argv) > 1 else "compact"
    {"compact": run_compact, "mem-write": run_mem_write,
     "mem-read": run_mem_read, "skill": run_skill}[which]()


if __name__ == "__main__":
    main()
