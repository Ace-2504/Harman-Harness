# Ace Studio — a desktop GUI for the Ace harness (phase-wise build plan)

A native **Windows** desktop app (PySide6) that is a graphical front-end over the
`ace` harness in this repo. This file is the build plan: the design language, the
architecture, and the phases. Build one phase at a time; each phase is a shippable
slice; verify before moving on.

## The "how to build anything polished" spine (applied to a desktop app)

- **ROLE** — build as a design-obsessed product engineer; the bar is *"would a
  top product team ship this?"*
- **PRIME DIRECTIVE** — one cohesive design language, applied *everywhere*. Every
  panel, button, and card belongs to the same system.
- **Design-system consistency** — one typography scale, one spacing scale, one
  radius/elevation language, one motion/interaction language.
- **Token + primitive architecture** — colors, spacing, radii, and type live as
  **tokens** (`gui/theme.py`), and widgets are styled from them so inconsistency
  is structurally hard. No hardcoded pixel/colour values scattered in `app.py`.
- **Cross-cutting quality** — resizes cleanly, keyboard-navigable with visible
  focus states, never freezes (agent runs off the UI thread). (No SEO — desktop.)
- **Execution mode** — design system first → build the shell → verify. **Finish
  each phase with a self-review**: it compiles, imports offscreen, and the phase's
  acceptance list is met.

## New design language (deliberately different from HARMAN)

HARMAN was a cool blue "research-lab" look. Ace Studio is a warm **"sunset"**
system: deep plum-charcoal surfaces with a **coral → amber** accent, and a warm
cream light theme. One restrained accent, hairline borders, generous spacing,
rounded panels, a subtle coral→amber gradient on the primary action only.

## Locked decisions

- Framework **PySide6 (Qt6)**; the core `ace/` package stays zero-dependency, the
  GUI is an optional add-on (`gui/` + `run_gui.py`, needs `pip install PySide6`).
- Backend **OpenRouter only** by default (Gemini not used): `run_gui.py` loads
  `.env.local` and, when `OPENROUTER_API_KEY` is set, swaps
  `provider.complete → openrouter.complete`. Default model
  `nvidia/nemotron-3-super-120b-a12b:free`; model switchable in the UI.
- **SQLite** under `%APPDATA%/AceStudio`. Font **sans-serif, 11pt**. Dark + light,
  top-right toggle, persisted.
- Apply the **HARMAN lessons up front**: word-wrap labels enable `heightForWidth`
  (or the last line clips); auto-scroll uses a `rangeChanged` stick-to-bottom
  (a fixed timer is unreliable); long tool output is a collapsible card.

## Architecture

```
run_gui.py                 launcher: load .env.local, wire OpenRouter, open window
gui/config.py              brand, models, data paths, font, context window
gui/theme.py               design tokens + dark/light palettes + Qt stylesheet
gui/store.py               SQLite: threads + messages, grouped + searchable
gui/worker.py              AgentWorker(QThread) running ace.Harness off the UI thread
gui/app.py                 MainWindow + primitives (bubbles, tool cards, gauge)
```

---

## PHASE 1 — Core shell (this build)
Window; left rail (brand, **New**, search over threads+messages, threads grouped
by working directory, account button); top bar (light/dark toggle right); center
(greeting when empty, else the live step-by-step transcript); prompt box
(working-dir picker, Ask-for-permission/Auto toggle, model switcher, context
gauge, Send / Ctrl+Enter). Agent runs on a background thread over OpenRouter;
steps stream in live; everything persists to SQLite; search filters; themes
toggle and persist.
**Acceptance:** `python run_gui.py` opens; type a task → steps stream; thread
saved under its directory; search finds it; both themes render; gauge moves;
offscreen import + compile clean.

## PHASE 2 — Projects, extra context, image attachments
Directory ⇄ Project scope (a Project = pinned dir + standing instructions); a "+"
to attach files as context; paste/drop image thumbnails.

## PHASE 3 — Custom skills by prompt + Settings + Stop
`create_skill` tool ("make a skill that…" writes `skills/<name>/SKILL.md`); a
Settings dialog (name, default model, theme, workdir, permission default); a Stop
button that cancels a run.

## PHASE 4 — Hardening & packaging
Friendly error cards + Retry; PyInstaller one-file `.exe`; README.
