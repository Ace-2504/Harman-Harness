"""Day 4 — Ace harness: the Harness class that composes the whole week.

Concept: everything built so far — provider, loop, tools, security, context,
memory, skills, session, subagent — is wired together here into one object you
construct and call. Harness owns the working directory, the tool set, the system
prompt, the durable session log, and the run loop with compaction and policy in
place.

Design rules:
- One working directory, resolved once and shared with every child. A child is
  ephemeral (persist=False) so its session log can never hijack --resume.
- The session log is the source of truth for crash recovery: every message is
  recorded as it lands, and the recorded index is clamped when compaction shrinks
  the in-memory list so nothing is double-written.
"""

import os

from . import context, memory, provider, session as session_mod, skills
from .loop import run_loop
from .security import Policy
from .subagent import subagent_tool
from .tools import core_tools, tool


class Harness:
    """A fully composed agent over one working directory."""

    def __init__(self, workdir=".", model=None, policy=None, extra_tools=None,
                 system_extra="", on_event=None, budget_tokens=600_000,
                 max_turns=120, session_path=None, enable_subagents=True,
                 persist=True, _depth=0):
        self.workdir = os.path.realpath(workdir)
        os.makedirs(self.workdir, exist_ok=True)
        self.model = model or os.environ.get("ACE_MODEL") or provider.DEFAULT_MODEL
        self.policy = policy or Policy("yolo")
        self._on_event = on_event or (lambda kind, payload: None)
        self.budget_tokens = budget_tokens
        self.max_turns = max_turns
        self.session_path = session_path
        self.persist = persist
        self._depth = _depth
        self.messages = []
        self._recorded = 0

        tools = {t.name: t for t in core_tools(self.workdir)}

        @tool("Save a durable note to project memory (ACE.md) for future sessions.",
              note="the fact to remember, one line")
        def remember(note):
            return memory.remember(self.workdir, note)

        tools["remember"] = remember

        if skills.catalog(self.workdir):
            @tool("Load a skill's full instructions by name.", name="the skill to load")
            def use_skill(name):
                return skills.read_skill(self.workdir, name)

            tools["use_skill"] = use_skill

        if enable_subagents:
            # Children run over the same dir and policy but never persist a session,
            # so a child log can never be picked up by resume().
            def make_child(depth):
                return Harness(workdir=self.workdir, model=self.model,
                               policy=self.policy, enable_subagents=True,
                               persist=False, _depth=depth)

            tools["spawn_agent"] = subagent_tool(make_child, depth=_depth, max_depth=2)

        for t in (extra_tools or []):
            tools[t.name] = t
        self.tools = tools

        extra = skills.catalog_prompt(self.workdir)
        if system_extra:
            extra = f"{extra}\n\n{system_extra}" if extra else system_extra
        self.system = memory.build_system_prompt(self.workdir, extra=extra)

    def resume(self, path=None):
        """Reload a prior session (newest if unspecified); return True if it had messages."""
        path = path or session_mod.latest(self.workdir)
        if not path:
            return False
        self.messages = session_mod.load(path)
        self.session_path = path
        self._recorded = len(self.messages)  # everything loaded is already on disk
        return bool(self.messages)

    def run(self, task):
        """Run one task to completion and return the final assistant text."""
        if self.persist and self.session_path is None:
            self.session_path = session_mod.new_session(self.workdir, task[:32])
        self.messages.append({"role": "user", "text": task})
        self._record()
        final = run_loop(self.model, self.system, self.messages, self.tools,
                         self._emit, self.policy.check, max_turns=self.max_turns,
                         before_turn=self._before_turn)
        self._record()
        return final

    def _before_turn(self, messages):
        """Compact history against the budget, keeping the recorded index valid."""
        new = context.compact(self.model, messages, self.budget_tokens)
        if len(new) < len(self.messages):  # compaction shrank the list
            self._recorded = min(self._recorded, len(new))
        self.messages = new
        return new

    def _emit(self, kind, payload):
        """Record any newly landed messages, then forward the event to the caller."""
        self._record()
        self._on_event(kind, payload)

    def _record(self):
        """Append messages beyond the recorded index to the session log."""
        if not self.persist or not self.session_path:
            return
        if self._recorded > len(self.messages):
            self._recorded = len(self.messages)
        while self._recorded < len(self.messages):
            session_mod.append(self.session_path, self.messages[self._recorded])
            self._recorded += 1
