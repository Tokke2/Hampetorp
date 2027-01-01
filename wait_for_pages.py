#!/usr/bin/env python3
"""Request a GitHub Pages rebuild and wait for that commit's deployment."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone


class PagesBuildError(RuntimeError):
    pass


def gh_json(args: list[str]) -> object:
    result = subprocess.run(["gh", *args], check=True, capture_output=True, text=True)
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise PagesBuildError("GitHub CLI returned invalid JSON") from exc


def page_runs_for_commit(runs: list[dict], branch: str, sha: str,
                         not_before: datetime) -> list[dict]:
    """Filter Pages deployment runs to the current branch commit and request."""
    found = []
    for run in runs:
        name = (run.get("workflowName") or "").lower().replace("_", "-")
        if "pages-build-deployment" not in name:
            continue
        if run.get("headBranch") != branch or (run.get("headSha") or "").lower() != sha.lower():
            continue
        try:
            created = datetime.fromisoformat(run["createdAt"].replace("Z", "+00:00"))
        except (KeyError, TypeError, ValueError):
            continue
        if created >= not_before:
            found.append(run)
    return sorted(found, key=lambda item: item.get("createdAt", ""), reverse=True)


def publish_and_wait() -> None:
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    branch = os.environ.get("DEFAULT_BRANCH", "main")
    if not repository or not os.environ.get("GH_TOKEN"):
        raise PagesBuildError("GITHUB_REPOSITORY och GH_TOKEN krävs för Pages-publicering")
    sha = subprocess.run(["git", "rev-parse", "HEAD"], check=True,
                         capture_output=True, text=True).stdout.strip()
    started = datetime.now(timezone.utc) - timedelta(seconds=5)
    subprocess.run(["gh", "api", "--method", "POST",
                    f"repos/{repository}/pages/builds"], check=True)

    deadline = time.monotonic() + 210
    run = None
    query = ["run", "list", "--branch", branch, "--limit", "20", "--json",
             "databaseId,workflowName,headSha,headBranch,createdAt"]
    while time.monotonic() < deadline:
        runs = gh_json(query)
        if isinstance(runs, list):
            matches = page_runs_for_commit(runs, branch, sha, started)
            if matches:
                run = matches[0]
                break
        time.sleep(3)
    if not run:
        raise PagesBuildError("Hittade ingen ny GitHub Pages-körning för commit " + sha[:12])

    run_id = str(run["databaseId"])
    print(f"Väntar på GitHub Pages-publicering för {sha[:12]} (körning {run_id})…", flush=True)
    subprocess.run(["gh", "run", "watch", run_id, "--exit-status"], check=True, timeout=600)


def main() -> None:
    try:
        publish_and_wait()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, PagesBuildError) as exc:
        print(f"GitHub Pages-publiceringen kunde inte bekräftas: {type(exc).__name__}",
              file=sys.stderr, flush=True)
        sys.exit(1)
    print("GitHub Pages-publiceringen är klar.", flush=True)


if __name__ == "__main__":
    main()
