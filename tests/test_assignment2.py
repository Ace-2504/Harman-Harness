"""Day 2 assignment 2 — offline checks for the new deny rule and file_outline.

No API calls: these prove the policy blocks the real dangerous command and that
the seventh tool behaves to its contract. Run with:  python tests/test_assignment2.py
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ace.security import Policy
from ace.tools import core_tools


def bash_call(command):
    return {"name": "bash", "args": {"command": command}}


def test_hf_deny_blocks_real_danger():
    """The Hugging Face Hub overwrite command is blocked in every mode."""
    dangerous = [
        "huggingface-cli upload harman/125M-slm ./checkpoints/final",
        "hf upload harman/125M-slm ./out --repo-type model",
        'python -c "model.push_to_hub(\'harman/125M-slm\')"',
        'python -c "HfApi().upload_folder(folder_path=\'out\', repo_id=\'harman/125M-slm\')"',
    ]
    # Even yolo mode must block these — the deny list is checked first.
    policy = Policy("yolo")
    for cmd in dangerous:
        reason = policy.check(bash_call(cmd))
        assert reason is not None, f"NOT BLOCKED: {cmd}"
        print(f"  blocked: {cmd}\n     -> {reason}")

    # A read-only Hub interaction (download) must still be allowed.
    allowed = "huggingface-cli download harman/125M-slm --local-dir ./in"
    assert policy.check(bash_call(allowed)) is None, "download should be allowed"
    print(f"  allowed: {allowed}")


def test_file_outline_contract():
    """file_outline returns a skeleton, and its two error messages are exact."""
    wd = tempfile.mkdtemp()
    tools = {t.name: t for t in core_tools(wd)}
    assert "file_outline" in tools, "file_outline must be a core tool"

    tools["write_file"].run(path="tokenizer.py", content=(
        "class BPETokenizer:\n"
        "    def __init__(self, vocab):\n"
        "        self.vocab = vocab\n"
        "    def encode(self, text):\n"
        "        return []\n"
        "def train(corpus, vocab_size):\n"
        "    return {}\n"))

    out = tools["file_outline"].run(path="tokenizer.py")
    print("  outline ->\n" + "\n".join("    " + l for l in out.splitlines()))
    assert "class BPETokenizer" in out
    assert "def encode(self, text)" in out
    assert "def train(corpus, vocab_size)" in out
    assert "L1" in out  # line numbers are present

    # Error 1: missing file names the recovery action (list_files).
    missing = tools["file_outline"].run(path="nope.py")
    assert missing == ("ERROR: no file at nope.py — call list_files to find the "
                       "exact relative path, then retry"), missing
    print(f"  missing-file error -> {missing}")

    # Error 2: unsupported type points at the right tool (read_file).
    tools["write_file"].run(path="README.md", content="# hi\n")
    unsupported = tools["file_outline"].run(path="README.md")
    assert unsupported.startswith("ERROR: file_outline only handles source files")
    assert "use read_file for README.md" in unsupported
    print(f"  unsupported-type error -> {unsupported}")


if __name__ == "__main__":
    print("test_hf_deny_blocks_real_danger:")
    test_hf_deny_blocks_real_danger()
    print("test_file_outline_contract:")
    test_file_outline_contract()
    print("\nALL CHECKS PASSED")
