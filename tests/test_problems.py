from mission.problems import check

NOW = 1_800_000_000
DAY = 86400


def server(**over):
    s = {"system": {"disk_total": 100, "disk_used": 20, "mem_available": 10**9, "temp": 40,
                    "battery": {"percent": 75, "status": "Charging"}},
         "services": [{"name": "hexcad-serve", "state": "active"}],
         "machines": [{"name": "server", "online": True}, {"name": "OTOS", "online": False}],
         "server_backup": NOW - DAY, "mirror": {"result": "success"}}
    s.update(over)
    return s


def texts(state, **kw):
    return [p["text"] for p in check(state, now=NOW, **kw)]


def test_all_good():
    assert texts({"server": server(), "laptop": {"backup": {"full": NOW - DAY}, "projects": []}}) == []


def test_finds_problems_errors_first():
    s = server(services=[{"name": "plum-hub", "state": "failed"}], server_backup=None,
               mirror={"result": "exit-code"})
    s["system"]["disk_used"] = 90
    lap = {"backup": {"full": NOW - 5 * DAY, "light": NOW - 4 * DAY},
           "projects": [{"id": "1.1", "name": "VL", "ci": {"state": "failure"}, "git": {"ahead": 2}}]}
    got = check({"server": s, "laptop": lap}, now=NOW)
    assert [p["level"] for p in got][:2] == ["error", "error"]
    t = [p["text"] for p in got]
    assert "Service plum-hub is failed" in t and "CI failing: VL" in t
    assert "Server disk 90% full" in t and "Laptop backup 4 days old" in t
    assert "Server has never been backed up (desktop off?)" in t
    assert "GitHub mirror failed (exit-code)" in t and "VL: 2 commit(s) not pushed" in t


def test_offline_machine_only_counts_when_always_on():
    assert texts({"server": server()}) == []
    assert texts({"server": server()}, always_on=["OTOS"]) == ["OTOS is offline"]


def test_low_battery_only_when_not_charging():
    s = server()
    s["system"]["battery"] = {"percent": 10, "status": "Charging"}
    assert texts({"server": s}) == []
    s["system"]["battery"]["status"] = "Discharging"
    assert texts({"server": s}) == ["Server battery 10 %, not charging"]
