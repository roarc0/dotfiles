#!/usr/bin/env sh
set -e

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
. "$APP_DIR/../../lib/apps.sh"
NAME=sonarr
IMAGE=lscr.io/linuxserver/sonarr:latest
QUADLET_DIR="$HOME/.config/containers/systemd"

setup() {
    mkdir -p ~/downloads/torrents/tv "$APP_DIR/config"
    [ ! -d /mnt/data ] || mkdir -p /mnt/data/media 2>/dev/null || true
}

case "$1" in
    install)
        # first install (no config yet): ask for the admin password, set it via API once up
        first=; [ -f "$APP_DIR/config/config.xml" ] || first=1
        [ -z "$first" ] || pass=$(ask_secret "$NAME password for admin")
        setup
        install_app
        [ -z "$first" ] || arr_set_login 8989 v3 "$APP_DIR/config/config.xml" "$pass"
        ;;
    stop)
        remove_app
        ;;
    update)
        mkdir -p ~/downloads/torrents/tv
        update_app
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
