# Day 3 — Assignment 3 results

Teaching Ace the project (embeddedTokenizer) and Harman's standards. All runs use
model `gemini-3.1-pro-preview`. Repos/paths and demos are reproducible via
`demos/day3_assignment3.py <scenario>`.

## 1. ACE.md — five first-hour facts

Written for the BPE-512 tokenizer repo. See
[embeddedTokenizer-ACE.md](embeddedTokenizer-ACE.md) (a copy of the `ACE.md`
placed in that repo): build command, test command (`npm run parity`), the
`vocab.bpe` source-of-truth constraint, the git-ignored training corpus
(known-broken on a fresh clone), and the load-bearing merge order convention.

## 2. Memory works — fresh-session transcript (no context but ACE.md)

Fresh process, **no tools available**, so a correct answer can only come from the
`ACE.md` baked into the system prompt.

```
Q: What breaks if you clone this repo and run training right away, and why?
A: If you clone the repo and run training right away, it will fail because the
   training corpus (e.g., english_dataset_40mb.txt) is git-ignored and not
   committed to the repository. You must supply your own text file for train()
   to work.
```

That fact exists nowhere in the model's training data — only in ACE.md.

## 3. One skill, same task, with vs. without — visibly different quality

Skill: [skills/code-review/SKILL.md](../skills/code-review/SKILL.md) — a fixed
review checklist (severity order, concrete failing input, fix, verdict, a "tests"
category). Task both times: *"Review the code in average.py and report the
problems you find."* The only difference between runs is whether the skill folder
is present.

**WITHOUT the skill** — a good but ad-hoc list; no severity structure, no verdict,
and it never flags the missing test:

> 1. IndexError (off-by-one) … 2. ZeroDivisionError … 3. Mutable default argument.

**WITH the skill** — severity-ordered by checklist category, each with a concrete
failing input and fix, it adds the Tests finding the other missed, and ends with a
decision:

> 1. **Crashes & errors** — `average([10])` → IndexError (loop runs one too many).
> 2. **Crashes & errors** — `average([])` / `average()` → ZeroDivisionError.
> 3. **Resource & state bugs** — mutable default `nums=[]`.
> 4. **Tests** — the code is completely untested; add `test_average_computes_correct_mean()`.
> **Verdict: block**

Same model, same bug, better review: the skill added structure, a verdict, and
caught a gap (missing test) the unaided run left out.

## 4. Compaction forced into view

Budget set to 600 tokens against a 6-file task (write + read-back each, then
SUMMARY.txt). The fold fired **four times**, each collapsing 9–13 messages to 7,
and the task still completed correctly (all six files + SUMMARY.txt written).

**What the summary lost (one sentence):** the summary recorded each file as
"created and read/verified" but dropped the concrete read-back evidence (the
actual line counts / content that `read_file` returned), collapsing a real
verification into an unbacked claim — so a subtly wrong write would have been
summarized as "verified."

**The change that would have kept it:** extend the summarization instruction to
preserve verification *results*, not just that a check happened. Applied in
`ace/context.py`:

> …unresolved errors, **the concrete result of any verification step (exact line
> counts, values, or command output — not merely that it was checked)**, and what
> remains to be done.

## 5. AGENTS.md support (with parent-directory walk-up)

`build_system_prompt` now also searches for `AGENTS.md`, walking up from the
working directory to the filesystem root (the way production harnesses and pi do),
so a repo-root file governs work done in a subfolder. Proven with a fresh session
whose working directory was a *subfolder*, answering a fact that lived only in the
`AGENTS.md` one level up:

```
workdir: .../ace_a3_agents/service      AGENTS.md: .../ace_a3_agents/AGENTS.md
Q: What PagerDuty schedule tracks on-call for this service?
A: The PagerDuty schedule that tracks on-call for this service is 'ACE-PRIMARY'.
```
