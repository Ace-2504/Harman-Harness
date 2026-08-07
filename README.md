# Ace

The smallest agent harness that still does the real job: read, write, run, and
verify code inside one directory, with durable sessions, context compaction,
skills, and sub-agents. Fourteen small files, **zero third-party dependencies** —
just the Python standard library and a Gemini API key.

## Run it

Set a key (either name works):

```bash
export ACE_API_KEY="…"      # or GEMINI_API_KEY
# optional: export ACE_MODEL="gemini-3.1-flash-lite"
```

Three forms, all `python3 -m ace`:

```bash
# 1. Headless — run one task and exit (defaults to yolo)
python3 -m ace -p "Create fib.py, run it, confirm fib(30)=832040" -d ./scratch

# 2. Interactive — a prompt loop (defaults to safe: approves writes/commands)
python3 -m ace -d ./scratch

# 3. Resume — continue the newest session after a crash or Ctrl-C
python3 -m ace --resume -d ./scratch
```

Flags: `-m/--model`, `--mode {safe,yolo,read-only}`, `--max-turns`.

## Anatomy, day by day

| Day | Files | What it adds |
| --- | --- | --- |
| 1 | `provider.py`, `loop.py` | the Gemini client and the agent loop |
| 2 | `tools.py`, `security.py` | the sandboxed toolbox and the policy gate |
| 3 | `context.py`, `memory.py`, `skills.py` | compaction, durable `ACE.md` memory, skills |
| 4 | `session.py`, `subagent.py`, `harness.py`, `__init__.py`, `__main__.py` | JSONL sessions + crash repair, sub-agents, the composed `Harness` |
| 5 | `cli.py`, `fleet.py` | the CLI front door and the parallel fleet runner |

## Compose it

`Harness` is a library too. Register an extra tool and hand it a task:

```python
from ace import Harness, tool

@tool("Add two integers.", a="first number", b="second number")
def add(a, b):
    return str(int(a) + int(b))

h = Harness(workdir=".", extra_tools=[add])
print(h.run("What is 2 plus 2? Use the add tool, then tell me."))
```

Build many things at once with the fleet:

```python
from ace import Harness, run_fleet

jobs = [
    {"name": "a", "workdir": "out/a", "task": "Write hello.py that prints hi."},
    {"name": "b", "workdir": "out/b", "task": "Write bye.py that prints bye."},
]
for r in run_fleet(jobs, lambda wd: Harness(workdir=wd)):
    print(r["name"], "ok" if r["ok"] else "FAILED")
```
