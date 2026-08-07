"""Background worker: runs the Ace harness off the UI thread.

ace.Harness.run() blocks and makes network calls, so it runs on a QThread and
re-emits loop events as Qt signals. The two prompt modes map onto ace.Policy:
Auto -> yolo, Ask -> safe with a UI approver that blocks the worker until answered.
"""

import threading

from PySide6 import QtCore

from ace import Harness, Policy
from . import config


class AgentWorker(QtCore.QThread):
    sig_assistant = QtCore.Signal(object)   # the reply dict (text, tool_calls, usage)
    sig_tool_end = QtCore.Signal(object)    # {"call":..., "result":...}
    sig_final = QtCore.Signal(str)
    sig_error = QtCore.Signal(str)
    sig_permission = QtCore.Signal(object, str)

    def __init__(self, workdir, model, messages, task, ask_permission):
        super().__init__()
        self.workdir = workdir
        self.model = model
        self.messages = messages
        self.task = task
        self.ask_permission = ask_permission
        self._perm_event = threading.Event()
        self._perm_result = False

    def _approve(self, call, reason):
        self._perm_event.clear()
        self.sig_permission.emit(call, reason)
        self._perm_event.wait()
        return self._perm_result

    def resolve_permission(self, allowed):
        self._perm_result = bool(allowed)
        self._perm_event.set()

    def run(self):
        policy = (Policy("safe", approver=self._approve) if self.ask_permission
                  else Policy("yolo"))

        def on_event(kind, payload):
            if kind == "assistant":
                self.sig_assistant.emit(payload)
            elif kind == "tool_end":
                self.sig_tool_end.emit(payload)

        try:
            # persist=False: the GUI's SQLite is the record; no .ace session files.
            h = Harness(workdir=self.workdir, model=self.model, policy=policy,
                        on_event=on_event, budget_tokens=config.COMPACT_BUDGET_TOKENS,
                        persist=False)
            h.messages = self.messages          # share the in-memory conversation
            final = h.run(self.task)            # appends the user turn, runs the loop
            self.sig_final.emit(final)
        except Exception as e:
            self.sig_error.emit(f"{type(e).__name__}: {e}")
