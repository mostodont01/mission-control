"""mission serve [--port N] | mission status | mission collect [--no-ci] | mission push URL [--no-ci]"""

import argparse
import json
import sys
import urllib.request


def push(url: str, data: dict) -> None:
    req = urllib.request.Request(url.rstrip("/") + "/api/push", json.dumps(data).encode(),
                                 {"Content-Type": "application/json", "X-Mission": "1"})
    urllib.request.urlopen(req, timeout=30).close()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="mission", description="One page for every project and machine.")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve", help="run the page (on the server)")
    s.add_argument("--port", type=int, default=None)
    sub.add_parser("status", help="print what the server sees (health, services, machines)")
    c = sub.add_parser("collect", help="print the laptop snapshot as JSON")
    c.add_argument("--no-ci", action="store_true")
    u = sub.add_parser("push", help="collect and send to the server")
    u.add_argument("url")
    u.add_argument("--no-ci", action="store_true")
    a = p.parse_args(argv)
    if a.cmd == "serve":
        from .server import PORT, Hub, make_server

        port = a.port or PORT
        print(f"mission control on http://127.0.0.1:{port}", flush=True)
        make_server(Hub(), port).serve_forever()
        return 0
    if a.cmd == "status":
        from .status import collect as server_status

        json.dump(server_status(), sys.stdout, indent=1)
        print()
        return 0
    from .collect import snapshot

    data = snapshot(with_ci=not a.no_ci)
    if a.cmd == "collect":
        json.dump(data, sys.stdout, indent=1)
        print()
        return 0
    push(a.url, data)
    print(f"pushed {len(data['projects'])} projects")
    return 0
