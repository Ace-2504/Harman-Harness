Here is an onboarding document to help you get up to speed with the BPE Tokenizer repository.

## 1. What this service does
This repository contains a byte-level byte-pair encoding (BPE) tokenizer built from scratch. It consists of two main parts:
- **Python Training Backend:** A Python script that trains a BPE tokenizer on a text corpus (10 MB of English text), learning a vocabulary of 512 tokens (256 base bytes + 256 merges).
- **Next.js Web Frontend:** An interactive, client-side web application that visualizes the tokenization process. It allows users to type text and see how it is split, encoded to bytes, merged into tokens, and decoded back, all in real-time within the browser without needing a backend server.

## 2. Where requests enter
Because the web application runs entirely client-side, there is no traditional server API for tokenization requests. Instead, user input enters directly through the UI:
- **User Input:** Requests enter via the `<textarea>` element in `web/components/Tokenizer.tsx` (line 97).
- **Processing:** As the user types, the React component calls `tokenizer.encodeDetailed(deferredText)` (`web/components/Tokenizer.tsx:31`), which executes the TypeScript port of the tokenizer to process the text locally in the browser.

## 3. Where state is written/persisted
The "state" of this application is the trained vocabulary (the ordered list of merges). It is persisted in two stages:
- **Source of Truth:** The Python training script (`tokenizer.py`) writes the learned merges to `vocab.bpe` via its `save` method (`tokenizer.py:73`). 
- **Web Frontend State:** The web app does not read `vocab.bpe` directly. Instead, a build script converts `vocab.bpe` into `web/lib/merges.json`. This JSON file is then statically imported by the TypeScript tokenizer (`web/lib/bpe.ts:9`) and serves as the state for the client-side application.

## 4. Three files to read first
To understand how this repository works, you should read these three files in order:

1. **`tokenizer.py`**
   *Why:* This is the source of truth for the entire project. It contains the core BPE logic, including the GPT-4 style regex pre-tokenization, the greedy merge training loop (`train` at line 33), and the logic to save the vocabulary (`save` at line 73). Understanding this file is essential before looking at the web port.

2. **`web/lib/bpe.ts`**
   *Why:* This is the TypeScript port of the tokenizer that powers the web demo. It replays the merges learned by Python so the app can run without a server. Pay special attention to the comments at the top (lines 11-36), which explain the subtle but critical differences between Python and JavaScript regular expressions (like possessive quantifiers and the `\s` character class) and how they are handled to maintain exact parity with the Python implementation.

3. **`web/components/Tokenizer.tsx`**
   *Why:* This is the main React component that ties the logic to the user interface. It shows where user input enters (`<textarea>` at line 97), how the tokenization is deferred for performance to prevent hanging the tab (`useDeferredValue` at lines 24-25), and how the interactive "Merge budget" slider dynamically rebuilds the tokenizer to show compression appearing one merge at a time.