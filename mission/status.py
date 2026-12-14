"""What the server sees itself: health, services, tailnet machines, backups, usage, printer."""

import glob
import json
import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

HOME = Path.home()
SERVICES = ["hexcad-serve", "prusa-workbench-viewer", "plum-hub", "wifi-watchdog", "battery-care",
            "tailscaled", "mission-control"]


def run(*cmd: str, timeout: int = 8) -> str | None:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def read(path, default=None):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return default


def system() -> dict:
    up = read("/proc/uptime")
    mem = {}
    for line in (read("/proc/meminfo") or "").splitlines():
        k, _, v = line.partition(":")
        mem[k] = int(v.split()[0]) * 1024 if v.split() else 0
    disk = shutil.disk_usage("/")
    temps = [int(t) / 1000 for t in (read(p) for p in glob.glob("/sys/class/thermal/thermal_zone*/temp"))
             if t and t.isdigit()]
    return {
        "uptime": float(up.split()[0]) if up else None,
        "load": os.getloadavg()[0],
        "mem_total": mem.get("MemTotal"), "mem_available": mem.get("MemAvailable"),
        "disk_total": disk.total, "disk_used": disk.used,
        "temp": max(temps) if temps else None,
        "battery": battery(read("/run/battery-care.state")),
        "wifi": watchdog(read("/run/wifi-watchdog.state")),
    }


def battery(state: str | None) -> dict | None:
    """'/run/battery-care.state' = '<hold|charge> <percent> <uV> <status>'."""
    parts = (state or "").split()
    try:
        return {"mode": parts[0], "percent": int(parts[1]), "status": parts[3]}
    except (IndexError, ValueError):
        return None


def watchdog(state: str | None) -> dict | None:
    """'/run/wifi-watchdog.state' = 'up <since>' or 'down <since>'."""
    parts = (state or "").split()
    try:
        return {"state": parts[0], "since": float(parts[1])}
    except (IndexError, ValueError):
        return None


def services(names=SERVICES) -> list[dict]:
    out = []
    for name in names:
        if run("systemctl", "list-unit-files", f"{name}.service", "--no-legend"):
            out.append({"name": name, "state": run("systemctl", "is-active", name) or "inactive"})
    return out


def machines(status_json: str | None) -> list[dict]:
    try:
        s = json.loads(status_json or "")
    except ValueError:
        return []
    rows = []
    me = s.get("Self") or {}
    if me:
        rows.append({"name": me.get("HostName"), "online": True, "os": me.get("OS"), "self": True})
    for p in (s.get("Peer") or {}).values():
        rows.append({"name": p.get("HostName"), "online": bool(p.get("Online")), "os": p.get("OS"),
                     "last_seen": p.get("LastSeen")})
    return sorted(rows, key=lambda r: (not r.get("self"), not r["online"], (r["name"] or "").lower()))


def server_backup(path=HOME / ".local/state/tablet-backup/last") -> float | None:
    """Time of the last backup to the desktop, None = never."""
    text = read(path)
    try:
        return float(text.split()[0]) or None if text else None
    except ValueError:
        return None


def unit_result(name: str) -> dict | None:
    out = run("systemctl", "show", f"{name}.service", "-p", "Result", "-p", "ExecMainExitTimestamp")
    if not out:
        return None
    kv = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
    return {"result": kv.get("Result"), "at": kv.get("ExecMainExitTimestamp") or None}


def usage(path=HOME / ".local/state/plum-hub/usage.json") -> dict | None:
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None


def printer(url="http://127.0.0.1:8791/api/printer") -> dict | None:
    try:
        with urllib.request.urlopen(url, timeout=25) as r:
            return json.loads(r.read())
    except (OSError, ValueError):
        return None


def collect() -> dict:
    return {
        "at": time.time(),
        "host": run("hostname") or "server",
        "system": system(),
        "services": services(),
        "machines": machines(run("tailscale", "status", "--json")),
        "server_backup": server_backup(),
        "mirror": unit_result("github-mirror"),
        "usage": usage(),
        "printer": printer(),
    }
