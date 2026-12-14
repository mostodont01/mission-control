import subprocess

from mission import collect, gitinfo


def git(path, *args):
    subprocess.run(["git", "-C", str(path), *args], check=True, capture_output=True)


def test_repo_slug():
    assert gitinfo.repo_slug("git@github.com:mostodont01/vl.git") == "mostodont01/vl"
    assert gitinfo.repo_slug("https://github.com/mostodont01/note-ocr") == "mostodont01/note-ocr"
    assert gitinfo.repo_slug(None) is None


def test_info_counts_dirty_and_unpushed(tmp_path):
    remote, repo = tmp_path / "remote.git", tmp_path / "repo"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(tmp_path, "init", "-q", "-b", "main", str(repo))
    git(repo, "config", "user.email", "t@t")
    git(repo, "config", "user.name", "t")
    (repo / "a").write_text("1")
    git(repo, "add", "a")
    git(repo, "commit", "-q", "-m", "first")
    git(repo, "remote", "add", "origin", str(remote))
    git(repo, "push", "-q", "-u", "origin", "main")
    (repo / "b").write_text("2")
    git(repo, "add", "b")
    git(repo, "commit", "-q", "-m", "second")
    (repo / "c").write_text("dirty")
    info = gitinfo.info(repo)
    assert info["subject"] == "second" and info["ahead"] == 1 and info["dirty"] == 1
    assert info["branch"] == "main" and info["last_commit"] > 0
    assert gitinfo.info(tmp_path) is None  # not a repo


def test_snapshot_without_ci(tmp_path, monkeypatch):
    (tmp_path / "r.md").write_text("| 1.1 | Thing | ok |\n")
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "1.1-thing.md").write_text("`~/Projects/x/missing`")
    snap = collect.snapshot(tmp_path / "r.md", tmp_path / "d", with_ci=False)
    assert snap["projects"][0]["name"] == "Thing" and snap["projects"][0]["git"] is None
