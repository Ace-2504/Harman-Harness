"""Background worker: runs the Ace harness off the UI thread.

Runs the loop on a QThread and re-emits its events as Qt signals. It also streams
the model's text as it arrives (via the OpenRouter provider's on_progress hook →
sig_token) and supports cooperative cancellation at each turn boundary (Stop).
"""

import threading

from PySide6 import QtCore

from ace import Harness, Policy, context, openrouter
from ace.loop import run_loop
from . import config


class _Cancelled(Exception):
    pass


class AgentWorker(QtCore.QThread):
    sig_assistant = QtCore.Signal(object)   # reply dict (text, tool_calls, usage)
    sig_tool_end = QtCore.Signal(object)    # {"call":..., "result":...}
    sig_token = QtCore.Signal(str)          # a streamed text fragment
    sig_final = QtCore.Signal(str)
    sig_error = QtCore.Signal(str)
    sig_permission = QtCore.Signal(object, str)

    def __init__(self, workdir, model, messages, ask_permission):
        super().__init__()
        self.workdir = workdir
        self.model = model
        self.messages = messages          # already includes the pending user turn
        self.ask_permission = ask_permission
        self._perm_event = threading.Event()
        self._perm_result = False
        self._cancel = False

    def _approve(self, call, reason):
        self._perm_event.clear()
        self.sig_permission.emit(call, reason)
        self._perm_event.wait()
        return self._perm_result

    def resolve_permission(self, allowed):
        self._perm_result = bool(allowed)
        self._perm_event.set()

    def cancel(self):
        self._cancel = True
        self._perm_result = False
        self._perm_event.set()

    def run(self):
        policy = (Policy("safe", approver=self._approve) if self.ask_permission
                  else Policy("yolo"))

        def on_event(kind, payload):
            if kind == "assistant":
                self.sig_assistant.emit(payload)
            elif kind == "tool_end":
                self.sig_tool_end.emit(payload)

        def on_progress(info):
            if info.get("kind") == "text" and info.get("text"):
                self.sig_token.emit(info["text"])

        def before_turn(messages):
            if self._cancel:
                raise _Cancelled()
            return context.compact(self.model, messages, config.COMPACT_BUDGET_TOKENS)

        openrouter.on_progress = on_progress
        openrouter.cancel_check = lambda: self._cancel   # stop the in-flight request
        try:
            h = Harness(workdir=self.workdir, model=self.model, policy=policy,
                        on_event=on_event, budget_tokens=config.COMPACT_BUDGET_TOKENS,
                        persist=False)
            h.messages = self.messages
            final = run_loop(self.model, h.system, self.messages, h.tools,
                             on_event, policy.check, max_turns=h.max_turns,
                             before_turn=before_turn)
            self.sig_final.emit(final)
        except (_Cancelled, openrouter.Cancelled):
            self.sig_final.emit("Stopped.")
        except Exception as e:
            self.sig_error.emit(f"{type(e).__name__}: {e}")
        finally:
            openrouter.on_progress = None
            openrouter.cancel_check = None
