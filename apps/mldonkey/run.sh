#!/usr/bin/env sh
set -e

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
. "$APP_DIR/../lib.sh"
NAME=mldonkey
IMAGE=docker.io/carlonluca/mldonkey:latest
QUADLET_DIR="$HOME/.config/containers/systemd"
STEALTH_DIR="/dev/shm/$NAME-stealth"
STEALTH_NAME="${NAME}-stealth"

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
    start)
        systemctl --user start $NAME
        ;;
    stop)
        systemctl --user stop $NAME
        ;;
    restart)
        systemctl --user restart $NAME
        ;;
    add-servers)
        # usage: add-servers [URL] [USER] [PASS]  — import a server.met into the running instance
        url="${2:-https://shortypower.org/server.met}"
        user="${3:-admin}"
        if [ -z "$4" ]; then
            printf 'password for %s: ' "$user" >&2; stty -echo; read -r pass; stty echo; echo >&2
        else pass="$4"; fi
        curl -sf -u "$user:$pass" "http://127.0.0.1:4080/submit?q=servers+$(printf '%s' "$url" | sed 's|:|%3A|g;s|/|%2F|g')" > /dev/null
        echo "added: $url"
        ;;
    stealth)
        # volatile instance entirely in RAM — dedicated tmpfs, no disk trace
        # offset ports: 4101/4180/4181 so it can run alongside the normal instance
        podman container exists "$STEALTH_NAME" 2>/dev/null && { echo "$STEALTH_NAME already running (stealth-stop first)"; exit 1; }
        sudo rm -rf "$STEALTH_DIR"
        sudo mkdir -p "$STEALTH_DIR"
        sudo mount -t tmpfs -o "size=${2:-16g},uid=$(id -u),gid=$(id -g)" tmpfs "$STEALTH_DIR"
        cp -a "$APP_DIR/config/." "$STEALTH_DIR/"
        # wipe partials from copied config so stealth starts clean
        rm -rf "$STEALTH_DIR/temp/"* "$STEALTH_DIR/incoming/"*
        podman run -d --name "$STEALTH_NAME" \
            -p 127.0.0.1:4101:4001 \
            -p 127.0.0.1:4180:4080 \
            -p 127.0.0.1:4181:4081 \
            -v "$STEALTH_DIR:/var/lib/mldonkey" \
            "$IMAGE"
        echo "stealth running — web UI on :4180, telnet on :4101"
        echo "RAM budget: ${2:-16g} (pass size as 2nd arg)"
        ;;
    stealth-stop)
        podman rm -f "$STEALTH_NAME" 2>/dev/null || true
        sudo umount "$STEALTH_DIR" 2>/dev/null || true
        sudo rm -rf "$STEALTH_DIR" 2>/dev/null || true
        echo "stealth stopped — all data gone"
        ;;
    clean)
        # remove partial downloads, temp files, old backups, and journald logs (requires service stopped)
        systemctl --user is-active --quiet $NAME && { echo "stop $NAME first"; exit 1; }
        podman unshare rm -rf "$APP_DIR/config/temp/"*
        podman unshare rm -rf "$APP_DIR/config/mldonkey_tmp/"* "$APP_DIR/config/mlnet_tmp/"*
        podman unshare rm -rf "$APP_DIR/config/old_config/"*
        journalctl --user -u $NAME --rotate --vacuum-time=0 2>/dev/null || true
        echo "cleaned partials, temp, backups, logs"
        ;;
    remove)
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
        echo "Usage: $0 {install|start|stop|restart|stealth|stealth-stop|clean|remove|update|add-servers|passwd|reset-passwd}"
        echo ""
        echo "  passwd [USER] [NEW]    set password of existing user, asks if NEW omitted (restarts daemon)"
        echo "  reset-passwd [USER]    blank password (restarts daemon), default admin"
        echo "  install              pull image, create config, start service"
        echo "  start                start service"
        echo "  stop                 stop service"
        echo "  restart              restart service"
        echo "  stealth [SIZE]       volatile instance in RAM (default 16g), ports 4180/4181/4101"
        echo "  stealth-stop         kill stealth instance, wipe all RAM data"
        echo "  clean                wipe partials, temp, backups, logs (stop first)"
        echo "  remove               stop and remove container + quadlet"
        echo "  update               pull latest image, restart service"
        echo "  add-servers [URL]    import server.met (default: shortypower.org)"
        exit 1
        ;;
esac
