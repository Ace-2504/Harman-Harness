# Tool contract — `file_outline` (written before implementation)

The seventh tool. Onboarding an unfamiliar repo means reading a lot of files just
to learn their *shape*. `read_file` returns every byte; `file_outline` returns
only the skeleton — the classes and functions and where they start — so the model
can map a file for a fraction of the tokens and then `read_file` only what
matters. It is a read-only tool and is added to `READ_TOOLS`, so it is available
even under `Policy("read-only")`.

## Schema

- **name:** `file_outline`
- **description:** "Outline a source file's structure: its class and function
  definitions with line numbers, without the full body. Use this to map an
  unfamiliar file cheaply, then read_file only the parts you need."
- **parameters:**
  - `path` (string, required): "source file path relative to the working
    directory (e.g. tokenizer.py or web/lib/bpe.ts)"

All parameters are string-typed, consistent with the rest of the toolbox.

## Successful result — shape

A header line naming the file and its length, then one line per definition,
indented to show nesting, each prefixed with its line number:

```
tokenizer.py (214 lines):
L15    class BPETokenizer
L23        def __init__(self, vocab)
L41        def encode(self, text)
L88        def decode(self, ids)
L140   def train(corpus, vocab_size)
```

- Python is parsed structurally (`ast`), so nesting and signatures are exact.
- JS/TS/C-family files are outlined heuristically (regex), so each hit is the
  trimmed declaration line rather than a reconstructed signature.
- A supported file with no definitions returns: `(no definitions found in <path>)`.

## The two error messages (exact text)

Each error tells the model what to do *next*, not merely that it failed.

1. **Missing file** — the path does not resolve to a file:
   ```
   ERROR: no file at <path> — call list_files to find the exact relative path, then retry
   ```
   (Directs the model to discover the real path instead of guessing again.)

2. **Unsupported file type** — the extension is not a known source language:
   ```
   ERROR: file_outline only handles source files (.py, .ts, .tsx, .js, .mjs, .c, .cpp, .h) — use read_file for <path>
   ```
   (Directs the model to the right tool for docs/data/config instead of retrying
   the wrong one.)

Escaping the working directory still raises `PermissionError` through `resolve()`
like every other path tool — that is the sandbox boundary, not a `file_outline`
error, and the loop surfaces it as a tool result.
