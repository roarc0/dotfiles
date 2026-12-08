#!/usr/bin/env sh
set -e

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
. "$APP_DIR/../lib.sh"
NAME=sonarr
IMAGE=lscr.io/linuxserver/sonarr:latest
QUADLET_DIR="$HOME/.config/containers/systemd"

setup() {
    mkdir -p ~/downloads/torrents /mnt/data/media "$APP_DIR/config"
}

link_quadlet() {
    mkdir -p "$QUADLET_DIR"
    ln -sf "$APP_DIR/$NAME.container" "$QUADLET_DIR/$NAME.container"
    systemctl --user daemon-reload
}

case "$1" in
    install)
        # first install (no config yet): ask for the admin password, set it via API once up
        first=; [ -f "$APP_DIR/config/config.xml" ] || first=1
        [ -z "$first" ] || pass=$(ask_secret "$NAME password for admin")
        setup
        podman pull "$IMAGE"
        link_quadlet
        systemctl --user start $NAME
        [ -z "$first" ] || arr_set_login 8989 v3 "$APP_DIR/config/config.xml" "$pass"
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
