"""Projects from ~/project-roadmap.md (overview table) + ~/project-roadmap/<#>-<name>.md."""

import re
from pathlib import Path

ROW = re.compile(r"^\|\s*(\d+\.\d+)\s*\|\s*(.+?)\s*\|\s*(.*?)\s*\|\s*$")
LOCAL = re.compile(r"`(~/Projects/[^`/\s]+/[^`/\s]+)`")
GITHUB = re.compile(r"github\.com/([\w-]+/[\w.-]+?)(?:[)\s,`]|\.git|$)")


def parse_table(text: str) -> list[dict]:
    out = []
    for line in text.splitlines():
        m = ROW.match(line)
        if m:
            out.append({"id": m.group(1), "name": _plain(m.group(2)), "status": _plain(m.group(3))})
    return out


def _plain(s: str) -> str:
    """Markdown bits the page doesn't render."""
    return re.sub(r"\*\*(.+?)\*\*", r"\1", s).replace("`", "")


def _words(s: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", s.lower()))


def detail_file(folder: Path, pid: str, name: str) -> Path | None:
    """The details file for a row; several can share a number (1.21), so pick by name."""
    files = sorted(folder.glob(f"{pid}-*.md"))
    if len(files) <= 1:
        return files[0] if files else None
    wanted = _words(name)
    return max(files, key=lambda f: len(_words(f.stem.split("-", 1)[1].replace("-", " ")) & wanted))


def parse_detail(text: str) -> dict:
    local = LOCAL.search(text)
    gh = GITHUB.search(text)
    return {"path": local.group(1) if local else None,
            "github": gh.group(1).removesuffix(".") if gh else None}


def load(main: Path, folder: Path) -> list[dict]:
    projects = parse_table(main.read_text("utf-8"))
    for p in projects:
        f = detail_file(folder, p["id"], p["name"])
        p.update(parse_detail(f.read_text("utf-8")) if f else {"path": None, "github": None})
        p["detail"] = f.name if f else None
    return projects
