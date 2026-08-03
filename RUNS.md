# RUNS.md — Day 2: what the agent actually costs

Baseline numbers for the Ace harness, model `gemini-3.1-pro-preview`. Reproduce
with:

```bash
python demos/day2_cost.py
```

The loop now surfaces the provider's `usage` block on every turn (input tokens,
output tokens, running total). Previously the loop threw these away.

## Cost table — three tasks of different sizes

| task    | turns | tokens in | tokens out |
|---------|------:|----------:|-----------:|
| trivial |     2 |       413 |         22 |
| medium  |     5 |     2,147 |         98 |
| wander  |     1 |       153 |         26 |

(Extra columns recorded per the assignment — wall clock and the in:out ratio:)

| task    | wall (s) | in:out |
|---------|---------:|-------:|
| trivial |    210.0 |  19:1  |
| medium  |    368.1 |  22:1  |
| wander  |     68.1 |   6:1  |

- **trivial** — "Flip a coin once and tell me heads or tails." One tool call, one
  answer.
- **medium** — "Roll one die at a time, keep a running total, stop at ≥ 12."
  Four separate `roll_dice` laps (rolled 4, 2, 4, 5 → 15) plus the final answer.
- **wander** — "Roll a single d6 until you roll a 7." My expected-to-fail task.

## Where the tokens went, and the number that surprised me

Input tokens dwarf output tokens in every run — the whole run's output is a
single short tool call plus a one-sentence answer, while the input is the entire
conversation **re-sent on every turn**. You can watch it accumulate in the medium
task: input per turn climbs 174 → 397 → 454 → 525 → 597 as each prior turn and
each tool result get replayed, so a 5-turn task costs 2,147 input tokens against
just 98 output — a **22:1 ratio**. That ratio is the surprise, and it is the
whole point of day 3: the input side is where the budget goes, and it grows with
history, not with the size of the answer. The second surprise was the
*expected-to-fail* task: it never wandered. Instead of looping to the turn limit,
the model reasoned in one turn that a six-sided die can't show a 7 and answered —
making the "failure" task the **cheapest** run (153 in / 26 out, 1 turn). Finally,
the "why did that one take so long?" answer is **not** tokens: at ~100 s per model
call for this thinking model, the medium task's 368 s is latency × 5 turns, not
size — a 5-turn task feels slow even though it is tiny in tokens.

## The break-it experiment (tool_call with no tool_result)

**Part 2 as written did NOT reject on Gemini.** After the assistant made a tool
call, the messages array looked like this:

```python
{'role': 'user', 'text': 'Roll 2 dice and tell me the total.'}
{'role': 'assistant', 'text': '', 'tool_calls': [
    {'name': 'roll_dice', 'args': {'count': '2'},
     'signature': 'EroDCrcDARFNMg99A1lVCtgODJ9uDsdY...'}]}   # thoughtSignature present
```

Commenting out the `tool_result` append and calling the API again produced **no
error** — Gemini accepted the dangling `functionCall` and simply continued
generating text. (This is the cross-provider gotcha to remember for day 4: on
Anthropic's API the same array is a hard 400 — `tool_use` ids without matching
`tool_result` blocks — but Gemini tolerates it. A missing `tool_result` is
therefore a *silent* correctness bug here, not a loud one.)

**What Gemini DOES reject** is the mirror problem the day-1 provider was built to
avoid: a `functionCall` part sent back **without its `thought_signature`**. That
is the exact 400 you will recognize on day 4:

```
HTTP 400: {
  "error": {
    "code": 400,
    "message": "Function call is missing a thought_signature in functionCall
    parts. This is required for tools to work correctly, and missing
    thought_signature may lead to degraded model performance. Additional data,
    function call `default_api:roll_dice` , position 2. Please refer to
    https://ai.google.dev/gemini-api/docs/thought-signatures for more details.",
    ...
```

This is why `provider._to_wire` echoes the stored signature as `thoughtSignature`
on every replayed tool call — drop it and the multi-turn tool round-trip breaks
with the error above.

## max_turns=1 — a stop vs. a status

Same task ("Roll 3 dice and tell me whether the total beats 10"), budget of 1.

- **Raw stop (no wrap-up):** the loop spends its one turn on the tool call, runs
  the tool, and ends. What the human sees is `''` — an empty string. The agent
  rolled the dice and then vanished mid-action with no answer.
- **With the wrap-up call:** after the budget is exhausted the loop appends
  "Turn limit reached; wrap up now." and makes one final tool-free call. What the
  human sees becomes a status:
  `"You rolled a 6, 4, and 1 for a total of 11. Yes, that beats 10!"`

The wrap-up costs one extra cheap turn (86 in / 27 out) and turns a silent stop
into a finished answer.
