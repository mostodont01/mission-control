"""Git and CI facts for a project folder (laptop side)."""

import json
import re
import subprocess
from pathlib import Path


def _git(path: Path, *args: str) -> str | None:
    r = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True, timeout=20)
    return r.stdout.strip() if r.returncode == 0 else None


def repo_slug(url: str | None) -> str | None:
    m = re.search(r"github\.com[:/]([\w-]+/[\w.-]+?)(?:\.git)?/?$", url or "")
    return m.group(1) if m else None


def info(path: Path) -> dict | None:
    if not (path / ".git").exists():
        return None
    last = _git(path, "log", "-1", "--format=%ct%x09%s")
    when, _, subject = (last or "").partition("\t")
    ahead = _git(path, "rev-list", "--count", "@{u}..HEAD")
    dirty = _git(path, "status", "--porcelain")
    return {
        "last_commit": int(when) if when.isdigit() else None,
        "subject": subject or None,
        "branch": _git(path, "branch", "--show-current"),
        "dirty": len(dirty.splitlines()) if dirty else 0,
        "ahead": int(ahead) if ahead and ahead.isdigit() else None,  # None = no upstream
        "remote": repo_slug(_git(path, "remote", "get-url", "origin")),
    }


def ci(slug: str) -> dict | None:
    """The newest GitHub Actions run (via the gh CLI, which has the login)."""
    try:
        r = subprocess.run(["gh", "run", "list", "-R", slug, "-L", "1", "--json",
                            "status,conclusion,displayTitle,createdAt,url,workflowName"],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    runs = json.loads(r.stdout or "[]")
    if not runs:
        return None
    run = runs[0]
    return {"state": run.get("conclusion") or run.get("status"), "title": run.get("displayTitle"),
            "url": run.get("url"), "at": run.get("createdAt")}
