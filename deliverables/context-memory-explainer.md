# Why the terminal harness "forgot" and the GUI didn't

A short case study in a subtle, instructive bug: the same model and the same
harness core behaved as if one had memory and the other had amnesia. The
difference was not the model — it was one line of plumbing.

## The symptom

Driving the agent from the terminal REPL (`demos/try_it.py`):

```
you> what is the latest file in my downloads folder?
ace> The latest file in your Downloads folder is TO-DO-YGO-SLM.txt …

you> now open the file and summarize its contents for me
ace> There are currently no files in the working directory. Could you please
     specify which file you would like me to open …?
```

The agent found the file one turn earlier, then acted as if it had never heard of
it. Driving the **same task** through the GUI, the agent remembered the file and
its path and opened it. Why?

## The foundation: an LLM is stateless

A large language model has **no memory of its own** between calls. It does not
remember your previous questions, its previous answers, or anything it looked up.
The only thing it knows on any given call is the **list of messages you send in
that call** (the `messages` array). If a fact is not physically in that array, it
does not exist to the model.

So "context/memory" is not a property of the model. It is a property of the
**harness** — the code around the model — which decides what goes into the
messages array each time. Whoever owns that array owns the memory.

## The bug: the REPL rebuilt the conversation every turn

The old REPL loop (before the fix) did this every time you pressed Enter:

```python
while True:
    task = input("you> ").strip()
    ...
    final = run_loop(model, system, [{"role": "user", "text": task}], ...)
    #                                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
    #                                a brand-new list with ONLY this turn's text
```

`run_loop` does fill that list with the model's replies and tool results while it
works — but the list is a throwaway. When the turn ends, only `final` (the text)
is kept; the list (with all its history) is discarded. Next turn, a fresh one-item
list is built again.

So every `you>` prompt is a **separate conversation with total amnesia.**

Turn-by-turn:

1. **"latest file in downloads?"** — inside this one turn the model chains several
   `bash` calls, sees the results, and correctly answers `TO-DO-YGO-SLM.txt`. This
   works because *within a single `run_loop` call* the tool results are appended
   to the list and re-sent on each internal step.
2. **"open the file and summarize it"** — a **new list with only this sentence**.
   The fact that "the file" = `TO-DO-YGO-SLM.txt` in `C:\Users\harma\Downloads`
   was in the previous turn's list, which was thrown away. With no referent, the
   model falls back to listing its working directory, finds nothing, and asks
   which file you mean.

The amnesia is strictly **between turns**, not within a turn.

## The GUI kept one growing conversation

The GUI keeps a single list, `self.messages`, that lives for the whole thread:

```python
self.messages.append(user_msg)                              # this turn's prompt
self.worker = AgentWorker(model, system, self.messages, …)  # pass the SAME list
```

`run_loop` appends every assistant reply and every tool result **into that same
list**, and it is never discarded. So the next turn already contains the entire
history — including the earlier `dir` output naming the file and its full path.
The model reads it and knows exactly what "the file" is.

That growing list is also what the GUI's **context gauge** measures and what
**compaction** folds when it gets large — features that were meaningless in the
amnesiac REPL because its history never grew past one message.

## The plain-English version

The AI is a brilliant consultant with **no long-term memory** — every time you
speak to them they have forgotten everything from before. The only thing they
know is the folder of notes you hand them at the start of each conversation.

- **The terminal tool** handed the consultant a folder containing **only your
  newest sentence** each time and shredded the previous notes. So when you said
  "open *the* file," they honestly answered: "Which file? I have no notes about a
  file."
- **The GUI** keeps a **running notebook**: every question, every answer, and
  everything looked up is added, and the consultant is handed the **whole
  notebook** each time. So "open the file" makes them flip back a page: "Ah — the
  file we found earlier, `TO-DO-YGO-SLM.txt` in Downloads."

Same consultant, same intelligence. One got a shredder, the other a notebook.

## The fix

Move the list **outside** the loop and append to it, instead of rebuilding it:

```python
messages = []                         # one conversation, created once
while True:
    task = input("you> ").strip()
    ...
    messages.append({"role": "user", "text": task})
    system = build_system_prompt(workdir, extra=...)   # rebuilt each turn is fine
    final = run_loop(model, system, messages, ..., before_turn=before_turn)
```

`run_loop` now accumulates history into the persistent `messages` list, and
`before_turn` compaction keeps it within budget as it grows.

## The takeaway

An agent's "memory" is an **engineering property of the harness, not the model.**
The identical model weights look forgetful or attentive depending entirely on how
the surrounding loop manages the message list. Get the plumbing right — one
persistent, growing conversation, compacted when needed — and the intelligence
that was always there simply shows up.
