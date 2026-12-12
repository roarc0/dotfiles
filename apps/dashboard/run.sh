#!/usr/bin/env sh
set -e

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
QUADLET_DIR="$HOME/.config/containers/systemd"

case "$1" in
    install|update)
        podman pull docker.io/library/nginx:alpine
        mkdir -p "$QUADLET_DIR"
        ln -sf "$APP_DIR/dashboard.container" "$QUADLET_DIR/dashboard.container"
        systemctl --user daemon-reload
        systemctl --user restart dashboard
        ;;
    stop)
        systemctl --user stop dashboard
        ;;
    *) echo "Usage: $0 {install|update|stop}" >&2; exit 1 ;;
esac
