#!/usr/bin/env sh
set -e

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
. "$APP_DIR/../lib.sh"
NAME=homeassistant
IMAGE=ghcr.io/home-assistant/home-assistant:stable
QUADLET_DIR="$HOME/.config/containers/systemd"

setup() {
    mkdir -p "$APP_DIR/config"
}

link_quadlet() {
    mkdir -p "$QUADLET_DIR"
    ln -sf "$APP_DIR/$NAME.container" "$QUADLET_DIR/$NAME.container"
    systemctl --user daemon-reload
}

install_panasonic_cc() {
    dir="$APP_DIR/config/custom_components/panasonic_cc"
    [ -d "$dir" ] && return
    tmp=$(mktemp -d)
    git clone --depth 1 https://github.com/sockless-coding/panasonic_cc.git "$tmp" >/dev/null 2>&1
    mkdir -p "$APP_DIR/config/custom_components"
    cp -r "$tmp/custom_components/panasonic_cc" "$dir"
    rm -rf "$tmp"
}

case "$1" in
    install)
        first=; [ -f "$APP_DIR/.env" ] || first=1
        if [ -n "$first" ]; then
            pan_user=$(printf 'Panasonic Comfort Cloud email: ' >&2; read -r u; printf '%s' "$u")
            pan_pass=$(ask_secret "Panasonic Comfort Cloud password")
            (umask 077; printf 'PANASONIC_USER=%s\nPANASONIC_PASS=%s\n' "$pan_user" "$pan_pass" > "$APP_DIR/.env")   # keys as in .env.example
        fi
        setup
        install_panasonic_cc
        podman pull "$IMAGE"
        link_quadlet
        systemctl --user start $NAME
        wait_http http://localhost:8123
        echo "ready at http://localhost:8123"
        echo "Panasonic CC integration installed — add it via Settings → Devices & Services → Add Integration → Panasonic Comfort Cloud"
        echo "credentials in $APP_DIR/.env"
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
