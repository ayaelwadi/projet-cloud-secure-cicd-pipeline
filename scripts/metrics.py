#!/usr/bin/env python3
"""DevSecOps metrics from the GitHub Actions history of the repository.

Prints a Markdown report: pipeline duration (PR / main), per-job duration, success rate,
blocked deliveries by control, and MTTR (time from a blocked run on a branch to the next green run).

Usage: python scripts/metrics.py [owner/repo] [--limit 100]   (requires an authenticated `gh` CLI)
"""

import argparse
import json
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime

WORKFLOW = "devsecops.yml"


def gh(*args: str, attempts: int = 4):
    """Run a gh command returning JSON; retry transient API errors (5xx, secondary rate limit)."""
    for attempt in range(1, attempts + 1):
        res = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")
        if res.returncode == 0:
            return json.loads(res.stdout)
        if attempt == attempts:
            raise SystemExit(f"gh {' '.join(args)} failed: {res.stderr.strip()}")
        time.sleep(2**attempt)


def ts(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def minutes(seconds: float) -> str:
    return f"{seconds / 60:.1f} min"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Markdown with accents/arrows on any console
    ap = argparse.ArgumentParser()
    ap.add_argument("repo", nargs="?", default="ayaelwadi/projet-cloud-secure-cicd-pipeline")
    ap.add_argument("--limit", type=int, default=100)
    args = ap.parse_args()

    runs = gh(
        "run", "list", "-R", args.repo, "--workflow", WORKFLOW, "--limit", str(args.limit),
        "--json", "databaseId,event,headBranch,conclusion,status,createdAt,updatedAt",
    )
    runs = [r for r in runs if r["status"] == "completed"]
    runs.sort(key=lambda r: r["createdAt"])

    durations = defaultdict(list)
    job_durations = defaultdict(list)
    blocked_by = Counter()
    for r in runs:
        jobs = gh("run", "view", str(r["databaseId"]), "-R", args.repo, "--json", "jobs")["jobs"]
        # pipeline duration = first job start -> last job end, excluding the production promotion
        # (which includes the time spent waiting for the manual approval)
        work = [j for j in jobs if j["name"] not in ("Promote to production (GitOps)", "Verify production (Argo CD sync)")]
        wspans = [(ts(j["startedAt"]), ts(j["completedAt"])) for j in work
                  if j["conclusion"] not in ("skipped", None) and j["startedAt"] and j["completedAt"]]
        if wspans:
            kind = "PR" if r["event"] == "pull_request" else "main"
            durations[kind].append((max(e for _, e in wspans) - min(s for s, _ in wspans)).total_seconds())
        for j in jobs:
            if j["conclusion"] == "success" and j["startedAt"] and j["completedAt"]:
                job_durations[j["name"]].append((ts(j["completedAt"]) - ts(j["startedAt"])).total_seconds())
            if j["conclusion"] == "failure" and j["name"] != "Quality gate":
                blocked_by[j["name"]] += 1

    # MTTR: on each branch, time between a failed run and the next successful run
    fixes = []
    by_branch = defaultdict(list)
    for r in runs:
        by_branch[r["headBranch"]].append(r)
    for branch_runs in by_branch.values():
        failed_at = None
        for r in branch_runs:
            if r["conclusion"] == "failure" and failed_at is None:
                failed_at = ts(r["createdAt"])
            elif r["conclusion"] == "success" and failed_at is not None:
                fixes.append((ts(r["updatedAt"]) - failed_at).total_seconds())
                failed_at = None

    total = len(runs)
    ok = sum(r["conclusion"] == "success" for r in runs)
    print(f"# DevSecOps metrics: {args.repo}\n")
    print(f"Runs analysed: **{total}** (succeeded: {ok}, failed or blocked: {total - ok}, "
          f"success rate: {100 * ok / total:.0f}%)\n" if total else "No runs.\n")
    print("| Pipeline | Runs | Median duration | Max duration |\n|---|---|---|---|")
    for kind, vals in durations.items():
        print(f"| {kind} | {len(vals)} | {minutes(statistics.median(vals))} | {minutes(max(vals))} |")
    print("\n| Job | Median duration (successful runs) |\n|---|---|")
    for name, vals in sorted(job_durations.items(), key=lambda kv: -statistics.median(kv[1])):
        print(f"| {name} | {minutes(statistics.median(vals))} |")
    print("\n| Blocking control | Runs |\n|---|---|")
    for name, n in blocked_by.most_common():
        print(f"| {name} | {n} |")
    if fixes:
        print(f"\n**MTTR** (from block to green run on the same branch): median {minutes(statistics.median(fixes))}, "
              f"over {len(fixes)} fix(es).")


if __name__ == "__main__":
    main()
