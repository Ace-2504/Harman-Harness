"""Day 1 — Ace harness: the agent loop.

Concept: the loop is the heartbeat of the harness. It calls the model, runs
whatever tools the model asks for, feeds the results back, and repeats until
the model answers in plain text or the turn budget runs out.

Design rules:
- The loop never crashes because a tool did. Unknown tools and tool
  exceptions become ordinary tool results the model can read and recover from.
- Every side effect the caller cares about is surfaced through on_event and
  gated through before_tool; the loop itself makes no policy decisions.
- before_turn is the seam where day 3 will plug in context compaction. Today
  it is honored but expected to be unused.
"""

from . import provider


def run_loop(model, system, messages, tools, on_event, before_tool,
             max_turns=80, before_turn=None):
    """Drive the model/tool conversation and return the final assistant text.

    tools maps name -> Tool, where a Tool has .spec (a {"schema": ...} dict)
    and .run (a callable taking keyword arguments). on_event(kind, payload)
    fires "assistant" after each reply and "tool_start"/"tool_end" around each
    execution. before_tool(call) returns None to allow or a reason string to
    block a call. before_turn, when given, may rewrite the message list in
    place before each model call.
    """
    for _ in range(max_turns):
        if before_turn is not None:
            # Day 3 uses this to compact history; the return value replaces the list.
            messages = before_turn(messages)

        reply = provider.complete(
            model, system, messages, [t.spec for t in tools.values()]
        )
        messages.append({
            "role": "assistant",
            "text": reply["text"],
            "tool_calls": reply["tool_calls"],
        })
        on_event("assistant", reply)

        if not reply["tool_calls"]:
            return reply["text"]

        for call in reply["tool_calls"]:
            on_event("tool_start", call)
            reason = before_tool(call)
            if reason is not None:
                result = f"BLOCKED: {reason}"
            elif call["name"] not in tools:
                result = f"ERROR: unknown tool {call['name']}"
            else:
                try:
                    result = tools[call["name"]].run(**call["args"])
                except Exception as e:
                    # A failing tool is data for the model, never a crash.
                    result = f"ERROR: {type(e).__name__}: {e}"
            messages.append({"role": "tool", "name": call["name"], "text": str(result)})
            on_event("tool_end", {"call": call, "result": result})

    # Budget exhausted: force one final, tool-free wrap-up turn.
    messages.append({"role": "user", "text": "Turn limit reached; wrap up now."})
    reply = provider.complete(model, system, messages, [])
    messages.append({
        "role": "assistant",
        "text": reply["text"],
        "tool_calls": reply["tool_calls"],
    })
    # The wrap-up is still a model reply: emit it so cost instrumentation
    # counts its tokens instead of silently dropping the final turn.
    on_event("assistant", reply)
    return reply["text"]
