"""Day 3 — Ace harness: durable project memory.

Concept: the system prompt is the agent's standing brief, rebuilt every run.
build_system_prompt assembles it from three layers — who Ace is, where it is
running, and what it has been told to remember about this project. remember()
writes that last layer to a file in the working directory, so a fact learned in
one conversation survives into every future one over the same directory.

Design rules:
- Memory is a plain file the human can read and edit (ACE.md), not a hidden store.
- The base prompt is behavior, not chatter: act, verify, don't loop on failure.
"""

import os
import sys

MEMORY_FILE = "ACE.md"

BASE_PROMPT = (
    "You are Ace, a small sharp coding agent working inside one directory with "
    "the tools provided. Act, don't narrate. Inspect before assuming. Prefer "
    "edit_file for small changes. Verify after building by running or re-reading. "
    "Never repeat a failing call unchanged. When complete, reply with a short "
    "summary and stop calling tools."
)


def build_system_prompt(workdir, extra=""):
    """Assemble the system prompt: base + environment + project memory + extra."""
    parts = [
        BASE_PROMPT,
        f"Platform: {sys.platform}. Working directory: {os.path.realpath(workdir)}",
    ]
    memory_path = os.path.join(workdir, MEMORY_FILE)
    if os.path.exists(memory_path):
        with open(memory_path, encoding="utf-8") as f:
            parts.append(f"Project memory ({MEMORY_FILE}):\n" + f.read())
    if extra:
        parts.append(extra)
    return "\n\n".join(parts)


def remember(workdir, note):
    """Append a note to ACE.md so it persists into future conversations."""
    with open(os.path.join(workdir, MEMORY_FILE), "a", encoding="utf-8") as f:
        f.write(f"- {note}\n")
    return f"Remembered in {MEMORY_FILE}"
