"""Day 4 — Ace harness: sub-agents.

Concept: spawn_agent lets the model hand a large, self-contained chunk of work to
a fresh child harness with its own clean context. The child cannot see this
conversation — it starts blank, does the task, and returns only its final report.
A depth limit stops a runaway tower of agents spawning agents.
"""

from .tools import tool


def subagent_tool(make_harness, depth=0, max_depth=2):
    """Build the spawn_agent Tool, closed over a factory for child harnesses."""

    @tool("Delegate a self-contained task to a fresh sub-agent that has its own "
          "clean context. The child cannot see this conversation, so describe the "
          "task completely. It returns the child's final report.",
          task="a complete, self-contained description of the task for the child")
    def spawn_agent(task):
        # Stop the recursion before agents spawning agents runs away.
        if depth >= max_depth:
            return "ERROR: sub-agent depth limit reached; do this task yourself"
        child = make_harness(depth + 1)
        return child.run(task)

    return spawn_agent
