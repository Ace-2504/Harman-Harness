"""Day 3 — Ace harness: skills.

Concept: a skill is a folder with a SKILL.md — a named, on-demand instruction
sheet the agent can load when a task calls for it. The catalog advertises what
exists (name + one-line description) cheaply in the system prompt; the full text
is only pulled in when the agent asks for it via the use_skill tool. This keeps
specialized know-how out of the base prompt until it is needed.

Design rules:
- Skills are data on disk, not code. Adding a skill changes behavior with no
  change to the harness.
- The catalog is a teaser (names and descriptions); read_skill is the payload.
"""

import os

SKILLS_DIR = "skills"


def catalog(workdir):
    """Map skill name -> {description, path} for every skills/<name>/SKILL.md."""
    root = os.path.join(workdir, SKILLS_DIR)
    result = {}
    if not os.path.isdir(root):
        return result
    for name in sorted(os.listdir(root)):
        skill_md = os.path.join(root, name, "SKILL.md")
        if not os.path.isfile(skill_md):
            continue
        description = ""
        with open(skill_md, encoding="utf-8") as f:
            for line in f:
                # Read the description from the front matter when present.
                if line.strip().lower().startswith("description:"):
                    description = line.split(":", 1)[1].strip()
                    break
        result[name] = {"description": description, "path": skill_md}
    return result


def catalog_prompt(workdir):
    """One-line-per-skill teaser for the system prompt, or '' when there are none."""
    entries = catalog(workdir)
    if not entries:
        return ""
    lines = ["Skills available (load one with the use_skill tool when relevant):"]
    lines += [f"- {name}: {meta['description']}" for name, meta in entries.items()]
    return "\n".join(lines)


def read_skill(workdir, name):
    """Return a skill's full SKILL.md text, or an error naming what is available."""
    entries = catalog(workdir)
    if name not in entries:
        available = ", ".join(entries) or "(none)"
        return f"ERROR: no skill named {name}. Available: {available}"
    with open(entries[name]["path"], encoding="utf-8") as f:
        return f.read()
