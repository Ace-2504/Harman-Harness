"""Day 5 — Ace harness: the fleet runner.

Concept: one harness builds one thing. A fleet builds many at once — each job in
its own directory, its own harness, its own session — and collects the reports.
This is how a batch of projects gets shipped in parallel from a list of specs.

Design rules:
- A job that raises does not sink the fleet: its exception becomes an ok=False
  report, so the other jobs still finish and the failure is visible in the table.
- Results come back in input order, so a caller can zip them against the jobs.
"""

from concurrent.futures import ThreadPoolExecutor


def run_fleet(jobs, make_harness, max_workers=4):
    """Run [{name, workdir, task}] jobs concurrently; return reports in order.

    make_harness(workdir) builds the harness for a job. Each job runs its task
    and reports {"name", "ok", "report"} — the final text on success, or the
    exception rendered as "<Type>: <message>" on failure.
    """
    def run_one(job):
        try:
            report = make_harness(job["workdir"]).run(job["task"])
            return {"name": job["name"], "ok": True, "report": report}
        except Exception as e:
            return {"name": job["name"], "ok": False, "report": f"{type(e).__name__}: {e}"}

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        return list(pool.map(run_one, jobs))
