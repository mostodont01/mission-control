from mission import roadmap

TABLE = """# Roadmap
| # | Project | Status |
|---|---|---|
| 1.2 | RoboCars V1 | **Top priority**: drives with the `pad` |
| 1.21 | HexCAD (own code-first CAD) | v0.1 |
| 1.21 | Anna (personal AI companion) | v0.2 |
| 3.1 | Dream Workshop | Long-term concept |
"""


def test_table():
    rows = roadmap.parse_table(TABLE)
    assert [r["id"] for r in rows] == ["1.2", "1.21", "1.21", "3.1"]
    assert rows[0]["status"] == "Top priority: drives with the pad"


def test_detail_paths():
    d = roadmap.parse_detail("**Repository:** [github.com/mostodont01/vl](https://github.com/mostodont01/vl) (local: `~/Projects/apps/vl`), public.")
    assert d == {"path": "~/Projects/apps/vl", "github": "mostodont01/vl"}
    d = roadmap.parse_detail("**Repository:** `~/Projects/robots/robocars`")
    assert d == {"path": "~/Projects/robots/robocars", "github": None}
    assert roadmap.parse_detail("Idea only.") == {"path": None, "github": None}


def test_load_picks_the_right_file_for_shared_numbers(tmp_path):
    main = tmp_path / "roadmap.md"
    main.write_text(TABLE)
    folder = tmp_path / "details"
    folder.mkdir()
    (folder / "1.21-hexcad.md").write_text("(local: `~/Projects/apps/hexcad`)")
    (folder / "1.21-anna.md").write_text("(local: `~/Projects/apps/anna`)")
    (folder / "1.2-robocars-v1.md").write_text("`~/Projects/robots/robocars`")
    got = {p["name"]: p["path"] for p in roadmap.load(main, folder)}
    assert got["HexCAD (own code-first CAD)"] == "~/Projects/apps/hexcad"
    assert got["Anna (personal AI companion)"] == "~/Projects/apps/anna"
    assert got["RoboCars V1"] == "~/Projects/robots/robocars"
    assert got["Dream Workshop"] is None
