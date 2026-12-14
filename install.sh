#!/usr/bin/env bash
# From the laptop: ./install.sh server
# Puts the page on the always-on machine (needs passwordless sudo there and tailscale)
# and a timer on this laptop that sends projects, git and CI every 10 minutes.
set -euo pipefail
HOST=${1:?usage: install.sh <ssh-host>}
HERE=$(cd "$(dirname "$0")" && pwd)

tar cf - -C "$HERE" --exclude=__pycache__ mission | ssh "$HOST" 'rm -rf ~/mission-control && mkdir -p ~/mission-control && tar xf - -C ~/mission-control'
ssh "$HOST" bash -s <<'REMOTE'
set -euo pipefail
NAME=$(tailscale status --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))')
CONF=~/.config/mission-control/config.json
if [ ! -f "$CONF" ]; then
  mkdir -p "$(dirname "$CONF")"
  cat > "$CONF" <<JSON
{
  "always_on": [],
  "links": [
    {"name": "Prusa Workbench", "url": "https://$NAME:8443"},
    {"name": "HexCAD", "url": "https://$NAME"}
  ]
}
JSON
fi
sudo -n tee /etc/systemd/system/mission-control.service >/dev/null <<UNIT
[Unit]
Description=Mission control (one page for every project and machine)
Wants=network-online.target
After=network-online.target

[Service]
User=$USER
WorkingDirectory=$HOME/mission-control
ExecStart=/usr/bin/python3 -m mission serve
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT
sudo -n systemctl daemon-reload
sudo -n systemctl enable mission-control.service
sudo -n systemctl restart mission-control.service
sudo -n tailscale serve --bg --https=8445 8792 >/dev/null
REMOTE

URL="https://$(ssh "$HOST" "tailscale status --json" | python3 -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))'):8445"
command -v mission >/dev/null || uv tool install -q -e "$HERE"
UNITS=~/.config/systemd/user
mkdir -p "$UNITS"
cat > "$UNITS/mission-push.service" <<UNIT
[Unit]
Description=Send projects, git and CI to mission control

[Service]
Type=oneshot
ExecStart=$HOME/.local/bin/mission push $URL
UNIT
cat > "$UNITS/mission-push.timer" <<UNIT
[Unit]
Description=Send to mission control every 10 minutes

[Timer]
OnBootSec=2min
OnUnitActiveSec=10min

[Install]
WantedBy=timers.target
UNIT
systemctl --user daemon-reload
systemctl --user enable --now mission-push.timer
systemctl --user start mission-push.service
echo "Mission control: $URL"
