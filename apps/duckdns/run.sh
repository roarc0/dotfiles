#!/usr/bin/env sh
set -e

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
. "$APP_DIR/../lib.sh"
NAME=duckdns
IMAGE=lscr.io/linuxserver/duckdns:latest
QUADLET_DIR="$HOME/.config/containers/systemd"

link_quadlet() {
    mkdir -p "$QUADLET_DIR"
    ln -sf "$APP_DIR/$NAME.container" "$QUADLET_DIR/$NAME.container"
    systemctl --user daemon-reload
}

case "$1" in
    install)
        # first install (no .env yet): take DUCKDNS_TOKEN or ask, store it in gitignored .env
        if [ ! -f "$APP_DIR/.env" ]; then
            tok="${DUCKDNS_TOKEN:-$(ask_secret "duckdns token")}"
            (umask 077; printf 'TOKEN=%s\n' "$tok" > "$APP_DIR/.env")   # keys as in .env.example
        fi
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
        echo "Usage: DUCKDNS_TOKEN=xxx $0 install"
        echo "       $0 {install|stop|update}"
        echo ""
        echo "  install  pull image, start service (needs DUCKDNS_TOKEN)"
        echo "  stop     stop and remove container + quadlet"
        echo "  update   pull latest image, restart service"
        exit 1
        ;;
esac
