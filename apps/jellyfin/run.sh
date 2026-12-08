#!/usr/bin/env sh
set -e

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
. "$APP_DIR/../lib.sh"
NAME=jellyfin
IMAGE=lscr.io/linuxserver/jellyfin:latest
QUADLET_DIR="$HOME/.config/containers/systemd"

setup() {
    mkdir -p ~/downloads/torrents ~/media/tv ~/media/movies "$APP_DIR/config"
}

link_quadlet() {
    mkdir -p "$QUADLET_DIR"
    ln -sf "$APP_DIR/$NAME.container" "$QUADLET_DIR/$NAME.container"
    systemctl --user daemon-reload
}

case "$1" in
    install)
        # first install (no db yet): ask for the admin password, run the startup wizard via API
        first=; podman unshare test -f "$APP_DIR/config/data/data/jellyfin.db" || first=1
        [ -z "$first" ] || pass=$(ask_secret "$NAME password for admin")
        setup
        podman pull "$IMAGE"
        link_quadlet
        systemctl --user start $NAME
        if [ -n "$first" ]; then
            u=http://localhost:8096
            wait_http "$u/System/Info/Public"
            j() { curl -sf -o /dev/null -H 'Content-Type: application/json' "$@"; }
            j -X POST "$u/Startup/Configuration" -d '{"UICulture":"en-US","MetadataCountryCode":"US","PreferredMetadataLanguage":"en"}'
            j "$u/Startup/User"   # materializes the default user before renaming it
            jq -nc --arg p "$pass" '{Name:"admin",Password:$p}' | j -X POST "$u/Startup/User" --data-binary @-
            j -X POST "$u/Startup/Complete"
            echo "login set: admin"
        fi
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
