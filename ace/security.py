"""Day 2 — Ace harness: the policy gate.

Concept: the loop calls before_tool(call) on every tool before it runs. This
module is that gate. It answers one question — may this call proceed? — and
returns None to allow or a human-readable reason to block. The loop turns a
blocked call into a "BLOCKED: <reason>" result the model must reckon with.

Design rules:
- Some commands are never allowed, in any mode. The deny list is checked first
  and cannot be waived by "yolo" — it guards against catastrophe, not policy.
- The three modes form a ladder: read-only (look, never touch), safe (touching
  needs an approver's yes), yolo (trust the agent, minus the deny list).
- The default approver refuses. A missing decision is a "no", never a silent yes.
"""

import re

# Read-only tools are always safe to run: they observe, they never change state.
# file_outline (day 2 assignment 2) only reads and skeletonizes source files.
READ_TOOLS = {"read_file", "list_files", "grep", "file_outline"}

# Shell commands matching any of these are blocked in every mode.
DENY_PATTERNS = [
    r"rm\s+(-\S+\s+)*-\S*[rf]\S*\s+(/|~|\$HOME)",  # rm -rf / | ~ | $HOME (any flag order)
    r"\bsudo\b",                                     # privilege escalation
    r"\bmkfs\b",                                     # reformat a filesystem
    r"\bdd\s+if=",                                   # raw disk imaging
    r"\bcurl\b[^|]*\|\s*sh\b",                       # curl ... | sh (pipe to shell)
    r"\bgit\s+push\b[^\n]*--force",                  # force-push history rewrite
    r">\s*/dev/sd",                                  # redirect onto a raw disk device
    # This environment's real danger: overwriting a trained model on the Hugging
    # Face Hub. Block the CLI uploads and the Python push paths (as run via -c).
    r"\b(huggingface-cli|hf)\s+upload\b",            # huggingface-cli/hf upload <repo>
    r"\.push_to_hub\s*\(",                           # model/tokenizer.push_to_hub(...)
    r"\bupload_folder\s*\(",                          # HfApi().upload_folder(...)
]


class Policy:
    """Decide whether a tool call may run, given a mode and an approver."""

    def __init__(self, mode="safe", approver=None):
        self.mode = mode
        # A missing approver means every safe-mode write is refused.
        self.approver = approver if approver is not None else (lambda call, reason: False)
        self._deny = [re.compile(p) for p in DENY_PATTERNS]

    def check(self, call):
        """Return None to allow the call, or a reason string to block it."""
        # 1. Catastrophic shell commands are blocked before anything else.
        if call["name"] == "bash":
            command = call.get("args", {}).get("command", "")
            for rx in self._deny:
                if rx.search(command):
                    return f"command matches deny pattern {rx.pattern!r}"
        # 2. Reads, and everything under yolo, are always allowed.
        if call["name"] in READ_TOOLS or self.mode == "yolo":
            return None
        # 3. Read-only mode forbids every remaining (writing) tool.
        if self.mode == "read-only":
            return f"read-only mode forbids {call['name']}"
        # 4. Safe mode defers to the approver; anything but yes is a block.
        if self.approver(call, f"{call['name']} wants to run in safe mode"):
            return None
        return f"{call['name']} was not approved"
