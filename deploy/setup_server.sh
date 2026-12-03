#!/usr/bin/env bash
# deploy/setup_server.sh
#
# Set up the realtime collector on a fresh Debian/Ubuntu server.
# Safe to run again: it updates the code and reinstalls the timer.
#
# Usage (on the server):
#   curl -fsSL https://raw.githubusercontent.com/Jongwan93/WaitWise/main/deploy/setup_server.sh | sudo bash
# or, from a clone:
#   sudo bash deploy/setup_server.sh

set -euo pipefail

REPO_URL="https://github.com/Jongwan93/WaitWise.git"
APP_DIR="/opt/waitwise"
DATA_DIR="/srv/waitwise/realtime"

echo "== Installing packages"
apt-get update -q
apt-get install -y -q git python3 unattended-upgrades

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

echo "== Creating the data folder"
mkdir -p "$DATA_DIR"
chown -R waitwise:waitwise /srv/waitwise

echo "== Installing the timer"
cp "$APP_DIR/deploy/waitwise-collector.service" /etc/systemd/system/
cp "$APP_DIR/deploy/waitwise-collector.timer" /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now waitwise-collector.timer

echo "== Done. Check it with:"
echo "   systemctl list-timers waitwise-collector.timer"
echo "   journalctl -u waitwise-collector.service -n 20"
echo "   tail $DATA_DIR/log/\$(date -u +%F).csv"
