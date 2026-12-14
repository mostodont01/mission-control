import json
import threading
import urllib.error
import urllib.request

import pytest

from mission import server, status


@pytest.fixture
def running(tmp_path, monkeypatch):
    monkeypatch.setenv("MISSION_CONFIG", str(tmp_path / "config.json"))
    (tmp_path / "config.json").write_text(json.dumps({"links": [{"name": "HexCAD", "url": "https://x"}]}))
    calls = []

    def fake():
        calls.append(1)
        return {"services": [{"name": "plum-hub", "state": "failed"}], "server_backup": 1.0}

    hub = server.Hub(collect=fake, folder=tmp_path / "state")
    srv = server.make_server(hub, port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", calls
    srv.shutdown()


def get(url, headers=None):
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=5) as r:
        return r.status, r.read(), r.headers.get("Content-Type")


def post(url, data, headers):
    req = urllib.request.Request(url, json.dumps(data).encode(), headers)
    with urllib.request.urlopen(req, timeout=5) as r:
        return r.status


def test_page_and_assets(running):
    base, _ = running
    code, body, ctype = get(base + "/")
    assert code == 200 and b"Mission control" in body and ctype.startswith("text/html")
    for name in ("app.js", "manifest.webmanifest", "icon.svg", "sw.js"):
        assert get(base + "/" + name)[0] == 200
    with pytest.raises(urllib.error.HTTPError) as e:
        get(base + "/../server.py")
    assert e.value.code == 404


def test_state_is_cached_and_has_problems(running):
    base, calls = running
    s = json.loads(get(base + "/api/state")[1])
    json.loads(get(base + "/api/state")[1])
    assert len(calls) == 1
    assert s["links"][0]["name"] == "HexCAD"
    assert "Service plum-hub is failed" in [p["text"] for p in s["problems"]]


def test_push_needs_the_header_and_a_snapshot(running):
    base, _ = running
    snap = {"from": "laptop", "projects": [{"id": "1.1", "name": "VL", "ci": {"state": "failure"}}]}
    with pytest.raises(urllib.error.HTTPError) as e:
        post(base + "/api/push", snap, {"Content-Type": "application/json"})
    assert e.value.code == 403
    with pytest.raises(urllib.error.HTTPError) as e:
        post(base + "/api/push", {"nope": 1}, {"X-Mission": "1"})
    assert e.value.code == 400
    assert post(base + "/api/push", snap, {"X-Mission": "1"}) == 200
    s = json.loads(get(base + "/api/state")[1])
    assert s["laptop"]["from"] == "laptop" and s["laptop"]["received"] > 0
    assert "CI failing: VL" in [p["text"] for p in s["problems"]]


def test_rejects_other_hosts(running):
    base, _ = running
    with pytest.raises(urllib.error.HTTPError) as e:
        get(base + "/api/state", {"Host": "evil.example"})
    assert e.value.code == 403
    assert get(base + "/api/state", {"Host": "evil.example", "Tailscale-User-Login": "me"})[0] == 200


def test_status_parsers():
    assert status.battery("hold 76 4010000 Charging") == {"mode": "hold", "percent": 76, "status": "Charging"}
    assert status.battery("") is None
    assert status.watchdog("up 1800000000.5") == {"state": "up", "since": 1800000000.5}
    ms = status.machines(json.dumps({"Self": {"HostName": "server", "OS": "linux"},
                                     "Peer": {"a": {"HostName": "OTOS", "Online": False, "LastSeen": "x"},
                                              "b": {"HostName": "laptop", "Online": True}}}))
    assert [m["name"] for m in ms] == ["server", "laptop", "OTOS"]
    assert status.machines("garbage") == []


def test_server_backup_file(tmp_path):
    f = tmp_path / "last"
    assert status.server_backup(f) is None
    f.write_text("1800000000 1790000000")
    assert status.server_backup(f) == 1800000000.0
