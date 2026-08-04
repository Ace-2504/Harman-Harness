"""Day 2 — Ace harness: the toolbox.

Concept: a Tool is the smallest thing the loop can run — a name, a schema the
provider understands, and a callable. The @tool decorator builds that schema
from a plain function's signature so tool authors write ordinary Python and
never hand-maintain JSON. core_tools gives the agent a real, sandboxed hand:
read, write, edit, run, list, grep, and outline, all confined to one working
directory. (file_outline is day 2's assignment-2 addition — the seventh tool.)

Design rules:
- Every parameter is string-typed on purpose. Models emit strings reliably; a
  tool that wants a number parses it (see bash's timeout), so the schema stays
  boring and the failure modes stay in one place.
- Every path crosses exactly one gate, resolve(), which refuses to leave the
  working directory. There is no second way to open a file in this module.
- Tools return strings, including their errors. A tool never raises to signal a
  user-level problem (missing snippet, timeout); it returns an ERROR string the
  model can read and recover from. Only a true sandbox breach raises.
"""

import ast
import fnmatch
import os
import re
import subprocess
from dataclasses import dataclass
from typing import Callable
import inspect

# Directories never worth walking into.
IGNORE = {".git", "node_modules", "__pycache__", ".venv"}

# Extensions file_outline knows how to skeletonize.
OUTLINE_EXTS = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs",
                ".c", ".cc", ".cpp", ".cxx", ".h", ".hpp", ".hh"}


def _py_signature(fn):
    """Render a Python function's parameter names, including *args/**kwargs."""
    a = fn.args
    names = [p.arg for p in a.posonlyargs + a.args]
    if a.vararg:
        names.append("*" + a.vararg.arg)
    names += [p.arg for p in a.kwonlyargs]
    if a.kwarg:
        names.append("**" + a.kwarg.arg)
    return ", ".join(names)


def _py_outline(source):
    """Outline a Python source string exactly, via the AST (nesting preserved)."""
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        return [f"L{e.lineno or 1}\t# could not parse: {e.msg}"]
    out = []

    def walk(node, depth):
        for child in getattr(node, "body", []):
            pad = "  " * depth
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out.append(f"L{child.lineno}\t{pad}def {child.name}({_py_signature(child)})")
                walk(child, depth + 1)
            elif isinstance(child, ast.ClassDef):
                out.append(f"L{child.lineno}\t{pad}class {child.name}")
                walk(child, depth + 1)

    walk(tree, 0)
    return out


# Declaration shapes for brace languages (JS/TS/C-family). Heuristic on purpose:
# we report the trimmed declaration line rather than reconstruct a signature.
_BRACE_DECLS = [
    re.compile(r"^\s*(export\s+)?(default\s+)?(abstract\s+)?class\s+\w+"),
    re.compile(r"^\s*(export\s+)?(default\s+)?(async\s+)?function\s*\*?\s*\w+"),
    re.compile(r"^\s*(export\s+)?(default\s+)?const\s+\w+\s*=\s*(async\s*)?(\([^)]*\)|\w+)\s*=>"),
    re.compile(r"^\s*(template\s*<[^>]*>\s*)?(struct)\s+\w+"),
]


def _brace_outline(source):
    """Outline a JS/TS/C-family source string heuristically, line by line."""
    out = []
    for i, line in enumerate(source.splitlines(), 1):
        if any(rx.match(line) for rx in _BRACE_DECLS):
            out.append(f"L{i}\t{line.strip()[:100]}")
    return out


@dataclass
class Tool:
    """A runnable tool: its name, the provider schema, and the callable."""
    name: str
    spec: dict
    run: Callable


def tool(description, **params):
    """Turn a function into a Tool, deriving its schema from the signature.

    params maps a parameter name to its human description. Arguments without a
    default become "required"; every property is typed as a string on purpose.
    """
    def decorator(fn):
        properties = {}
        required = []
        for pname, param in inspect.signature(fn).parameters.items():
            properties[pname] = {"type": "string", "description": params.get(pname, "")}
            # A parameter with no default is something the model must supply.
            if param.default is inspect.Parameter.empty:
                required.append(pname)
        spec = {"schema": {
            "name": fn.__name__,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
            },
        }}
        return Tool(name=fn.__name__, spec=spec, run=fn)
    return decorator


def core_tools(workdir):
    """Return the seven filesystem/shell tools, all confined to workdir."""
    root = os.path.realpath(workdir)

    def resolve(path):
        """Map a user path into the sandbox, or refuse if it escapes."""
        full = os.path.realpath(os.path.join(root, path))
        # A real breach is the one case in this module that raises.
        if full != root and not full.startswith(root + os.sep):
            raise PermissionError(f"{path!r} escapes the working directory")
        return full

    @tool("Read a file, returned as 1-based 'N<TAB>line' rows.",
          path="file path relative to the working directory")
    def read_file(path):
        with open(resolve(path), encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
        rows = [f"{i + 1}\t{line}" for i, line in enumerate(lines[:4000])]
        if len(lines) > 4000:
            rows.append(f"... [truncated; {len(lines)} lines total]")
        return "\n".join(rows)

    @tool("Write a file, creating parent directories as needed.",
          path="destination path", content="full file contents")
    def write_file(path, content):
        full = resolve(path)
        os.makedirs(os.path.dirname(full) or root, exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
        return f"Wrote {len(content)} chars to {path}"

    @tool("Replace one exact snippet in a file; the snippet must be unique.",
          path="file to edit", old="exact text to find", new="replacement text")
    def edit_file(path, old, new):
        full = resolve(path)
        with open(full, encoding="utf-8") as f:
            text = f.read()
        count = text.count(old)
        # Uniqueness is the whole safety story of an edit: 0 or many is a refusal.
        if count == 0:
            return "ERROR: snippet not found — read the file and copy it exactly"
        if count > 1:
            return f"ERROR: snippet appears {count} times — include more context to make it unique"
        with open(full, "w", encoding="utf-8") as f:
            f.write(text.replace(old, new, 1))
        return f"Edited {path}"

    @tool("Run a shell command in the working directory and return its output.",
          command="the shell command", timeout="seconds before giving up")
    def bash(command, timeout="120"):
        try:
            proc = subprocess.run(command, shell=True, cwd=root, timeout=float(timeout),
                                  capture_output=True, text=True)
        except subprocess.TimeoutExpired:
            return f"ERROR: timed out after {timeout}s"
        output = (proc.stdout or "") + (proc.stderr or "")
        if len(output) > 12000:
            # Keep the head and tail; the middle is rarely where the answer is.
            output = output[:6000] + "\n... [output truncated] ...\n" + output[-6000:]
        if not output:
            return f"(exit {proc.returncode}, no output)"
        return output

    @tool("List files under the working directory matching a glob.",
          pattern="glob against the relative path or basename")
    def list_files(pattern="**/*"):
        matches = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in IGNORE]
            for name in filenames:
                rel = os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, "/")
                if fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(name, pattern):
                    matches.append(rel)
        matches.sort()
        if len(matches) > 500:
            extra = len(matches) - 500
            matches = matches[:500] + [f"... and {extra} more"]
        return "\n".join(matches)

    @tool("Search file contents for a regex, returning path:lineno: text.",
          regex="regular expression to search for",
          pattern="glob limiting which files are searched")
    def grep(regex, pattern="*"):
        rx = re.compile(regex)
        hits = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in IGNORE]
            for name in filenames:
                rel = os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, "/")
                if not (fnmatch.fnmatch(rel, pattern) or fnmatch.fnmatch(name, pattern)):
                    continue
                try:
                    with open(os.path.join(dirpath, name), encoding="utf-8", errors="replace") as f:
                        for lineno, line in enumerate(f, 1):
                            if rx.search(line):
                                hits.append(f"{rel}:{lineno}: {line.rstrip(chr(10))[:200]}")
                                if len(hits) >= 200:
                                    return "\n".join(hits)
                except OSError:
                    continue
        return "\n".join(hits)

    @tool("Outline a source file's structure: its class and function definitions "
          "with line numbers, without the full body. Use this to map an unfamiliar "
          "file cheaply, then read_file only the parts you need.",
          path="source file path relative to the working directory "
               "(e.g. tokenizer.py or web/lib/bpe.ts)")
    def file_outline(path):
        full = resolve(path)
        # Each error names the next action, not just the failure.
        if not os.path.isfile(full):
            return f"ERROR: no file at {path} — call list_files to find the exact relative path, then retry"
        ext = os.path.splitext(full)[1].lower()
        if ext not in OUTLINE_EXTS:
            return (f"ERROR: file_outline only handles source files "
                    f"(.py, .ts, .tsx, .js, .mjs, .c, .cpp, .h) — use read_file for {path}")
        with open(full, encoding="utf-8", errors="replace") as f:
            source = f.read()
        defs = _py_outline(source) if ext == ".py" else _brace_outline(source)
        if not defs:
            return f"(no definitions found in {path})"
        return f"{path} ({source.count(chr(10)) + 1} lines):\n" + "\n".join(defs)

    return [read_file, write_file, edit_file, bash, list_files, grep, file_outline]
