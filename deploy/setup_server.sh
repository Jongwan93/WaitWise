#!/usr/bin/env bash
# deploy/setup_server.sh
#
# Set up the realtime collector, the daily schedule (GTFS) update and the API
# on a fresh Debian/Ubuntu server.
# Safe to run again: it updates the code, reinstalls the timers and restarts the API.
#
# Usage (on the server):
#   curl -fsSL https://raw.githubusercontent.com/Jongwan93/WaitWise/main/deploy/setup_server.sh | sudo bash
# or, from a clone:
#   sudo bash deploy/setup_server.sh

set -euo pipefail

REPO_URL="https://github.com/Jongwan93/WaitWise.git"
APP_DIR="/opt/waitwise"
DATA_DIR="/srv/waitwise/realtime"
GTFS_DIR="/srv/waitwise/gtfs"
VENV_DIR="/opt/waitwise-venv"

echo "== Installing packages"
apt-get update -q
apt-get install -y -q git python3 python3-venv unattended-upgrades

echo "== Turning on automatic security updates"
dpkg-reconfigure -f noninteractive unattended-upgrades

echo "== Creating the waitwise user"
id waitwise >/dev/null 2>&1 || useradd --system --create-home --shell /usr/sbin/nologin waitwise

echo "== Getting the code"
if [ -d "$APP_DIR/.git" ]; then
    git -C "$APP_DIR" pull --ff-only
else
    git clone --depth 1 "$REPO_URL" "$APP_DIR"
fi

echo "== Installing the API packages"
[ -d "$VENV_DIR" ] || python3 -m venv "$VENV_DIR"
"$VENV_DIR/bin/pip" install -q --upgrade pip
"$VENV_DIR/bin/pip" install -q -r "$APP_DIR/requirements-server.txt"

echo "== Creating the data folders"
mkdir -p "$DATA_DIR" "$GTFS_DIR"
chown -R waitwise:waitwise /srv/waitwise

echo "== Installing the timers"
for unit in waitwise-collector waitwise-gtfs; do
    cp "$APP_DIR/deploy/$unit.service" "$APP_DIR/deploy/$unit.timer" /etc/systemd/system/
done
systemctl daemon-reload
systemctl enable --now waitwise-collector.timer waitwise-gtfs.timer

echo "== Getting the schedule (first run takes a few minutes)"
systemctl start waitwise-gtfs.service || echo "   GTFS update failed, see: journalctl -u waitwise-gtfs.service"

echo "== Starting the API on port 8000"
cp "$APP_DIR/deploy/waitwise-api.service" /etc/systemd/system/
systemctl daemon-reload
systemctl enable waitwise-api.service
systemctl restart waitwise-api.service

echo "== Done. Check it with:"
echo "   systemctl list-timers 'waitwise-*'"
echo "   journalctl -u waitwise-gtfs.service -n 20"
echo "   journalctl -u waitwise-collector.service -n 20"
echo "   tail $DATA_DIR/log/\$(date -u +%F).csv"
echo "   systemctl status waitwise-api.service --no-pager"
echo "   curl -s localhost:8000/api/status"
