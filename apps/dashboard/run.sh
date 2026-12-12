#!/usr/bin/env sh
set -e

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
. "$APP_DIR/../../lib/apps.sh"
NAME=dashboard
IMAGE=docker.io/library/nginx:alpine
QUADLET_DIR="$HOME/.config/containers/systemd"

case "$1" in
    install|update)
        update_app
        ;;
    stop)
        systemctl --user stop dashboard
        ;;
    *) echo "Usage: $0 {install|update|stop}" >&2; exit 1 ;;
esac
