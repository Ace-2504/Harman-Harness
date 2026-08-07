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

import os

from . import provider
from .harness import Harness
from .security import Policy

BOLD, DIM, RESET = "\033[1m", "\033[2m", "\033[0m"

_stream_bytes = {"n": 0}


def _load_env_local():
    """Load KEY=VALUE lines from .env.local (cwd and repo root) into the env."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for base in (os.getcwd(), repo_root):
        path = os.path.join(base, ".env.local")
        if not os.path.exists(path):
            continue
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _wire_provider():
    """Swap in OpenRouter when OPENROUTER_API_KEY is set; return the active name.

    Every caller looks provider.complete up on the module at call time, so this
    one rebinding redirects the loop, the compactor, and the sub-agents at once.
    """
    if os.environ.get("OPENROUTER_API_KEY"):
        from . import openrouter
        openrouter.set_key(os.environ["OPENROUTER_API_KEY"])
        openrouter.on_progress = _on_stream
        provider.complete = openrouter.complete           # the one-line provider swap
        os.environ.setdefault("ACE_MODEL", openrouter.DEFAULT_MODEL)
        return "openrouter"
    return "gemini"


def _on_stream(info):
    """Live byte counter while a reply streams in, so a long write never looks hung."""
    _stream_bytes["n"] += info["bytes"]
    label = (f"composing {info['name']}" if info["kind"] == "tool" and info["name"]
             else "composing tool args" if info["kind"] == "tool" else "reply")
    sys.stderr.write(f"\r  {DIM}… {label} ({_stream_bytes['n']}b){RESET}      ")
    sys.stderr.flush()


def _clip(text, n=110):
    text = str(text).replace("\n", " ")
    return text if len(text) <= n else text[:n] + "…"


def _fmt_args(args):
    return ", ".join(f"{k}={_clip(v, 50)}" for k, v in (args or {}).items())


def _printer(kind, payload):
    """Render loop events: assistant text plain, tool calls + dimmed first result."""
    if kind == "assistant":
        if _stream_bytes["n"]:  # clear the live streaming line before printing the turn
            sys.stderr.write("\r" + " " * 60 + "\r")
            sys.stderr.flush()
            _stream_bytes["n"] = 0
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

    _load_env_local()          # keys from .env.local (Gemini and/or OpenRouter)
    active = _wire_provider()  # swap to OpenRouter when its key is present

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

    print(f"ace · provider={active} · model={harness.model} · mode={mode} · jail={harness.workdir}")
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
