#!/usr/bin/env sh
set -e

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
. "$APP_DIR/../lib.sh"
NAME=portainer
IMAGE=docker.io/portainer/portainer-ce:latest
QUADLET_DIR="$HOME/.config/containers/systemd"

link_quadlet() {
    mkdir -p "$QUADLET_DIR"
    ln -sf "$APP_DIR/$NAME.container" "$QUADLET_DIR/$NAME.container"
    systemctl --user daemon-reload
}

case "$1" in
    install)
        # first install (no db yet): ask for the admin password (portainer wants >= 12 chars), init via API
        first=; [ -f "$APP_DIR/data/portainer.db" ] || first=1
        [ -z "$first" ] || pass=$(ask_secret "$NAME password for admin (min 12 chars)")
        mkdir -p "$APP_DIR/data"
        podman pull "$IMAGE"
        link_quadlet
        systemctl --user start $NAME
        if [ -n "$first" ]; then
            wait_http https://localhost:9443/api/system/status
            # init needs the one-time setup token portainer prints at startup
            tok=$(podman logs $NAME 2>&1 | sed -n 's/\x1b\[[0-9;]*m//g; s/.*setup_token=\([^ ]*\).*/\1/p' | tail -1)
            jq -nc --arg p "$pass" '{Username:"admin",Password:$p}' \
                | curl -skf -o /dev/null -H 'Content-Type: application/json' -H "X-Setup-Token: $tok" \
                      --data-binary @- https://localhost:9443/api/users/admin/init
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
        echo "  install  pull image, start service"
        echo "  stop     stop and remove container + quadlet"
        echo "  update   pull latest image, restart service"
        exit 1
        ;;
esac
