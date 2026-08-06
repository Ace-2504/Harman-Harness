# ACE.md — first-hour facts for BPE-512

Five things a new colleague needs before touching this repo. The tokenizer is
pure Python (`tokenizer.py`); `web/` is a Next.js visualiser that re-implements
it in TypeScript for the browser.

- **Build command.** The Python tokenizer needs no build. The web app builds with
  `npm run build` from `web/`. After any change to the merges, regenerate the
  browser's copy with `npm run build:vocab` (rebuilds `web/lib/merges.json` from
  `vocab.bpe`).

- **Test command.** `npm run parity` from `web/`. It dumps Python's output and
  checks the TypeScript port reproduces it exactly (currently 15,003 assertions
  over 225,626 tokens, zero mismatches). This is the test that matters — it is
  what guarantees the browser tokenizes identically to Python.

- **Constraint people keep forgetting.** `vocab.bpe` is the single source of
  truth and Python is authoritative; the TypeScript is only a *replay* of those
  merges. If you retrain or touch `tokenizer.py`, you must regenerate `vocab.bpe`,
  run `npm run build:vocab` to refresh `merges.json`, and re-run `npm run parity`
  — otherwise the web demo silently diverges from Python.

- **Known-broken.** Cloning and running training out of the box fails: the
  training corpus (e.g. `english_dataset_40mb.txt`) is git-ignored and not
  committed — only the trained artifacts (`vocab.bpe`, `readable.vocab`) are.
  `train()` needs a text file you supply yourself. (Also: `embed.py` runs ids
  through an *untrained* `nn.Embedding`, so its output is illustrative only, not
  meaningful vectors.)

- **Non-obvious convention.** Merges in `vocab.bpe` are stored in learned order,
  and that order is load-bearing: the first *N* lines are themselves a complete,
  valid tokenizer with a `256 + N` vocabulary. The demo's merge slider depends on
  this. Never sort or reorder `vocab.bpe`, and only ever append new merges.
