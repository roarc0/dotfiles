#!/usr/bin/env sh
set -e

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
. "$APP_DIR/../lib.sh"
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

# Write USER's password hash straight into users.ini while mlnet is stopped.
# ponytail: console `useradd` changes it in memory only; this mlnet build never writes users.ini back,
# so changes made through the web UI/telnet are lost on restart. Only edits existing users.
write_hash() {
    user="$1"
    hash=$(printf '%s' "$2" | openssl dgst -md4 -provider legacy -provider default | awk '{print toupper($2)}')
    podman unshare grep -q "user_name = $user\$" "$APP_DIR/config/users.ini" || { echo "no user '$user' in users.ini"; exit 1; }
    # real hash is user_pass in users2; the legacy "(admin, ...)" line is ignored by mlnet
    podman unshare sed -i "/user_name = $user\$/,/user_pass/ s/user_pass = \"[0-9A-F]*\"/user_pass = \"$hash\"/" \
        "$APP_DIR/config/users.ini"
    podman unshare chown 1000:1000 "$APP_DIR/config/users.ini"   # mlnet runs as uid 1000 in the image
}

set_passwd() {
    systemctl --user stop $NAME
    write_hash "$1" "$2"
    systemctl --user start $NAME
}

case "$1" in
    passwd)
        # usage: passwd [USER] [NEWPASS]  (asks if NEWPASS omitted)
        pass="${3:-$(ask_secret "new password for ${2:-admin}")}"
        set_passwd "${2:-admin}" "$pass"
        echo "${2:-admin} password set (restarted $NAME)"
        ;;
    reset-passwd)
        set_passwd "${2:-admin}" ""
        echo "${2:-admin} password reset to empty (restarted $NAME)"
        ;;
    install)
        # first install (no users.ini yet): ask for the admin password, write its hash before first start
        first=; podman unshare test -f "$APP_DIR/config/users.ini" || first=1
        [ -z "$first" ] || pass=$(ask_secret "$NAME password for admin")
        setup
        [ -z "$first" ] || write_hash admin "$pass"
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
        echo "Usage: $0 {install|stop|update|passwd|reset-passwd}"
        echo ""
        echo "  passwd [USER] [NEW]    set password of existing user, asks if NEW omitted (restarts daemon)"
        echo "  reset-passwd [USER]    blank password (restarts daemon), default admin"
        echo "  install  pull image, create config, start service"
        echo "  stop     stop and remove container + quadlet"
        echo "  update   pull latest image, restart service"
        exit 1
        ;;
esac
