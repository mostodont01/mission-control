"""Turns the state into a short list of things that need attention."""

import time

DAY = 86400


def check(state: dict, now: float | None = None, always_on=()) -> list[dict]:
    now = now or time.time()
    out = []

    def add(level, text, where=None):
        out.append({"level": level, "text": text, "where": where})

    srv = state.get("server") or {}
    sysinfo = srv.get("system") or {}
    if sysinfo.get("disk_total") and sysinfo["disk_used"] / sysinfo["disk_total"] > 0.85:
        add("warn", f"Server disk {sysinfo['disk_used'] / sysinfo['disk_total']:.0%} full", "server")
    if sysinfo.get("mem_available") is not None and sysinfo["mem_available"] < 150 * 2**20:
        add("warn", "Server low on memory", "server")
    if (sysinfo.get("temp") or 0) > 75:
        add("warn", f"Server hot: {sysinfo['temp']:.0f} °C", "server")
    bat = sysinfo.get("battery") or {}
    if bat.get("percent") is not None and bat["percent"] < 20 and bat.get("status") != "Charging":
        add("error", f"Server battery {bat['percent']} %, not charging", "server")
    for s in srv.get("services") or []:
        if s["state"] != "active":
            add("error", f"Service {s['name']} is {s['state']}", "server")
    for m in srv.get("machines") or []:
        if m["name"] in always_on and not m["online"]:
            add("error", f"{m['name']} is offline", "machines")
    if srv:
        last = srv.get("server_backup")
        if not last:
            add("warn", "Server has never been backed up (desktop off?)", "backups")
        elif now - last > 3 * DAY:
            add("warn", f"Server backup {int((now - last) // DAY)} days old", "backups")
        mirror = srv.get("mirror") or {}
        if mirror.get("result") not in (None, "success"):
            add("warn", f"GitHub mirror failed ({mirror['result']})", "backups")

    lap = state.get("laptop") or {}
    backup = lap.get("backup") or {}
    last = max(backup.get("full") or 0, backup.get("light") or 0)
    if backup and now - last > 3 * DAY:
        add("warn", f"Laptop backup {int((now - last) // DAY)} days old", "backups")
    for p in lap.get("projects") or []:
        ci = p.get("ci") or {}
        if ci.get("state") in ("failure", "startup_failure", "timed_out"):
            add("error", f"CI failing: {p['name']}", p["id"])
        git = p.get("git") or {}
        if git.get("ahead"):
            add("info", f"{p['name']}: {git['ahead']} commit(s) not pushed", p["id"])
    order = {"error": 0, "warn": 1, "info": 2}
    return sorted(out, key=lambda x: order[x["level"]])
