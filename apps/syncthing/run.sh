#!/usr/bin/env sh
set -e

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
. "$APP_DIR/../lib.sh"
NAME=syncthing
IMAGE=docker.io/syncthing/syncthing:latest
QUADLET_DIR="$HOME/.config/containers/systemd"

link_quadlet() {
    mkdir -p "$QUADLET_DIR"
    ln -sf "$APP_DIR/$NAME.container" "$QUADLET_DIR/$NAME.container"
    systemctl --user daemon-reload
}

case "$1" in
    install)
        # first install (no data yet): ask for the GUI password, generate config with it before first start
        first=; [ -d "$APP_DIR/data" ] || first=1
        [ -z "$first" ] || pass=$(ask_secret "$NAME GUI password for admin")
        mkdir -p "$APP_DIR/data"
        podman pull "$IMAGE"
        if [ -n "$first" ]; then   # syncthing bcrypts it; password via stdin so it never shows in ps
            printf '%s' "$pass" | podman run --rm -i --userns=keep-id -v "$APP_DIR/data:/var/syncthing" "$IMAGE" \
                generate --home=/var/syncthing/config --gui-user=admin --gui-password=-
        fi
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
        echo "  install  pull image, start service"
        echo "  stop     stop and remove container + quadlet"
        echo "  update   pull latest image, restart service"
        exit 1
        ;;
esac
