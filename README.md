# Mission control

One page for every project and machine, on the always-on `server` tablet and installable on the phone.

- **Needs attention:** failing CI, unpushed commits, stopped services, old or missing backups, full disk, low battery, offline machines (only the ones listed in `always_on`).
- **Machines** on the tailnet, **server** health (memory, disk, temperature, battery, Wi-Fi), **services**, **backups** (server, laptop, GitHub mirror), **Claude usage** and the **printer** (from Plum hub).
- **Projects** from `~/project-roadmap.md` + `~/project-roadmap/*.md`: status, last commit, CI, uncommitted / unpushed. Search, filter, sort; tap a row for the full status.

How it fits together: `mission serve` (Python stdlib only) runs on the server at 127.0.0.1:8792, and `tailscale serve` puts it on the tailnet at `https://<server>:8445`. The laptop runs `mission push` every 10 minutes (a systemd user timer): it reads the roadmap, the git repos and CI (via `gh`) and sends them in. The page itself only reads.

```bash
./install.sh server          # server service + laptop timer
mission collect --no-ci      # what the laptop would send
mission status               # what the server sees (run on the server)
uv run pytest
```

Server config: `~/.config/mission-control/config.json` (`always_on`: machines that should never be offline; `links`: buttons on the page).

## License

MIT
