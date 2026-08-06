---
name: code-review
description: Review code against a fixed engineering checklist, most severe first.
---

# Code review checklist

When reviewing code, work through these categories in order and report findings
as a numbered list, **most severe first**. For each finding give: the category,
the exact line or symbol, why it is wrong (a concrete failing input or scenario),
and the fix. End with a one-line verdict: block, or approve-with-nits.

1. **Correctness** — wrong output, off-by-one, boundary and empty-input cases,
   incorrect logic. State the input that breaks it.
2. **Crashes & errors** — unhandled exceptions, index/key errors, division by
   zero, None/undefined access.
3. **Resource & state bugs** — mutable default arguments, shared mutable state,
   unclosed files/handles, leaks.
4. **Security** — injection, unvalidated input, secrets in code, unsafe eval.
5. **Clarity** — misleading names, dead code, needless complexity.
6. **Tests** — is the change covered? Name the one test that should exist and
   does not.

Do not invent problems to fill categories. If a category is clean, skip it.
Praise is not a finding — only report what should change.
