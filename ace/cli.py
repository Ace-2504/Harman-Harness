"""Day 5 — Ace harness: the command-line front door.

Concept: the CLI is the product's face. It runs one prompt headlessly for
scripts and pipelines, or opens an interactive loop for a session at the
keyboard. Either way it is a thin shell over Harness: build one, optionally
resume it, and drive it. The event printer turns the loop's events into a
readable transcript; the approver turns safe-mode into a y/N gate.

Design rules:
- Headless defaults to yolo (a script has already decided to trust the agent);
  interactive defaults to safe (a human is watching and can approve).
- Ctrl-C never loses work: the session log is already on disk, so an interrupt
  just reports how to --resume.
"""

import argparse
import sys

from . import provider
from .harness import Harness
from .security import Policy

BOLD, DIM, RESET = "\033[1m", "\033[2m", "\033[0m"


def _clip(text, n=110):
    text = str(text).replace("\n", " ")
    return text if len(text) <= n else text[:n] + "…"


def _fmt_args(args):
    return ", ".join(f"{k}={_clip(v, 50)}" for k, v in (args or {}).items())


def _printer(kind, payload):
    """Render loop events: assistant text plain, tool calls + dimmed first result."""
    if kind == "assistant":
        for call in payload["tool_calls"]:
            print(f"  {BOLD}{call['name']}{RESET}({_clip(_fmt_args(call['args']), 120)})")
        if payload["text"]:
            print(payload["text"])
    elif kind == "tool_end":
        result = str(payload["result"]).strip()
        first = result.splitlines()[0] if result else "(no output)"
        print(f"    {DIM}{_clip(first, 160)}{RESET}")


def _approver(call, reason):
    """Safe-mode gate: show the call and ask before it runs."""
    answer = input(f"  approve {call['name']}({_clip(_fmt_args(call['args']), 120)})? [y/N] ")
    return answer.strip().lower() in ("y", "yes")


def main(argv=None):
    """Entry point for ``python3 -m ace`` and the ``ace`` command."""
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(prog="ace", description="Ace — the smallest agent harness")
    ap.add_argument("-p", "--prompt", help="run one task headlessly and exit")
    ap.add_argument("-d", "--workdir", default=".", help="the directory the agent may act in")
    ap.add_argument("-m", "--model", help="override the model")
    ap.add_argument("--mode", choices=["safe", "yolo", "read-only"],
                    help="permission mode (default: safe interactively, yolo with -p)")
    ap.add_argument("--resume", action="store_true", help="continue the newest session")
    ap.add_argument("--max-turns", type=int, default=120)
    args = ap.parse_args(argv)

    headless = bool(args.prompt)
    mode = args.mode or ("yolo" if headless else "safe")
    harness = Harness(workdir=args.workdir, model=args.model,
                      policy=Policy(mode, approver=_approver), on_event=_printer,
                      max_turns=args.max_turns)
    if args.resume:
        harness.resume()

    if headless:
        harness.run(args.prompt)
        return 0

    print(f"ace · model={harness.model} · mode={mode} · jail={harness.workdir}")
    print("Type a task. Ctrl-D to exit.")
    while True:
        try:
            task = input("\nace> ").strip()
        except EOFError:
            print()
            break
        except KeyboardInterrupt:
            print()
            continue
        if not task:
            continue
        try:
            harness.run(task)
        except KeyboardInterrupt:
            print(f"\n[interrupted] the session log is safe: {harness.session_path}")
            print(f"[interrupted] continue it with:  python3 -m ace --resume -d {harness.workdir}")
    return 0
