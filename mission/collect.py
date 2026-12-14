"""The laptop's snapshot: projects with git + CI, and the laptop backup."""

import json
import os
import socket
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import gitinfo, roadmap

HOME = Path.home()


def laptop_backup(state=HOME / ".local/state/laptop-backup/state.json") -> dict | None:
    try:
        s = json.loads(Path(state).read_text())
    except (OSError, ValueError):
        return None
    return {"full": s.get("full"), "light": s.get("light")}


def project(p: dict, with_ci: bool = True) -> dict:
    path = Path(os.path.expanduser(p["path"])) if p.get("path") else None
    p = dict(p)
    p["git"] = gitinfo.info(path) if path and path.is_dir() else None
    slug = (p["git"] or {}).get("remote") or p.get("github")
    p["github"] = slug
    p["ci"] = gitinfo.ci(slug) if with_ci and slug else None
    return p


def snapshot(main: Path = HOME / "project-roadmap.md", folder: Path = HOME / "project-roadmap",
             with_ci: bool = True) -> dict:
    projects = roadmap.load(main, folder)
    with ThreadPoolExecutor(8) as pool:
        projects = list(pool.map(lambda p: project(p, with_ci), projects))
    return {"from": socket.gethostname(), "at": time.time(), "projects": projects,
            "backup": laptop_backup()}
