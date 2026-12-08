#!/usr/bin/env sh
set -e

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
. "$APP_DIR/../lib.sh"
NAME=transmission
IMAGE=lscr.io/linuxserver/transmission:latest
QUADLET_DIR="$HOME/.config/containers/systemd"

setup() {
    mkdir -p ~/downloads/torrents "$APP_DIR/config"
    if [ ! -f "$APP_DIR/config/settings.json" ]; then
        cp "$APP_DIR/config/settings.json.example" "$APP_DIR/config/settings.json"
    fi
}

link_quadlet() {
    mkdir -p "$QUADLET_DIR"
    ln -sf "$APP_DIR/$NAME.container" "$QUADLET_DIR/$NAME.container"
    systemctl --user daemon-reload
}

case "$1" in
    install)
        # first install (no settings.json yet): ask for the web password, store USER/PASS in gitignored .env.
        # The linuxserver image re-applies them on every start (and turns auth OFF if they're missing).
        if [ ! -f "$APP_DIR/config/settings.json" ] && [ ! -f "$APP_DIR/.env" ]; then
            pass=$(ask_secret "$NAME password for admin")
            (umask 077; printf 'USER=admin\nPASS=%s\n' "$pass" > "$APP_DIR/.env")   # keys as in .env.example
        fi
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
