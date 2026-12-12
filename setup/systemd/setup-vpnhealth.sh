#!/usr/bin/env bash

SERVICE=vpnhealth
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

cp "$SCRIPT_DIR/$SERVICE.service" /etc/systemd/system/
cp "$SCRIPT_DIR/$SERVICE.timer" /etc/systemd/system/

mkdir -p /usr/local/bin/
cp "$SCRIPT_DIR/$SERVICE.sh" /usr/local/bin
chmod +x /usr/local/bin/$SERVICE.sh

systemctl enable $SERVICE.service $SERVICE.timer
