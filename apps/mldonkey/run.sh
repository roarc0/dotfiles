#!/usr/bin/env sh
set -e

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
NAME=mldonkey
IMAGE=docker.io/carlonluca/mldonkey:latest
QUADLET_DIR="$HOME/.config/containers/systemd"

setup() {
    mkdir -p "$APP_DIR/config"
    for f in "$APP_DIR"/config/*.example; do
        target="${f%.example}"
        [ -f "$target" ] || cp "$f" "$target"
    done
}

link_quadlet() {
    mkdir -p "$QUADLET_DIR"
    ln -sf "$APP_DIR/$NAME.container" "$QUADLET_DIR/$NAME.container"
    systemctl --user daemon-reload
}

case "$1" in
    install)
        setup
        podman pull "$IMAGE"
        link_quadlet
        systemctl --user start $NAME
        ;;
    stop)
        systemctl --user stop $NAME 2>/dev/null || true
        systemctl --user disable $NAME 2>/dev/null || true
        rm -f "$QUADLET_DIR/$NAME.container"
        systemctl --user daemon-reload
        podman rm -f $NAME 2>/dev/null || true
        ;;
    update)
        podman pull "$IMAGE"
        link_quadlet
        systemctl --user restart $NAME
        ;;
    *)
        echo "$NAME — podman quadlet service"
        echo ""
        echo "Usage: $0 {install|stop|update}"
        echo ""
        echo "  install  pull image, create config, start service"
        echo "  stop     stop and remove container + quadlet"
        echo "  update   pull latest image, restart service"
        exit 1
        ;;
esac
