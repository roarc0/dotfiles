# Linux app helpers, sourced by apps/*/run.sh (systemd user manager and Podman).

# ask_secret PROMPT -> prints $PASSWORD if set, else asks (hidden input) twice
ask_secret() {
    if [ -n "$PASSWORD" ]; then printf '%s' "$PASSWORD"; return; fi
    [ -t 0 ] || { echo "no tty: set PASSWORD=... to install non-interactively" >&2; exit 1; }
    while :; do
        printf '%s: ' "$1" >&2; stty -echo; read -r p1; stty echo; echo >&2
        printf 'again: ' >&2;   stty -echo; read -r p2; stty echo; echo >&2
        [ -n "$p1" ] && [ "$p1" = "$p2" ] && break
        echo "empty or mismatch, retry" >&2
    done
    printf '%s' "$p1"
}

# wait_http URL [SECONDS] -> wait until URL answers 2xx/3xx
wait_http() {
    i=0
    until curl -skfo /dev/null "$1"; do
        i=$((i + 1)); [ $i -ge "${2:-90}" ] && { echo "timeout waiting for $1" >&2; exit 1; }
        sleep 1
    done
}

# arr_set_login PORT APIVER CONFIG_XML PASS -> enable forms login admin/PASS (sonarr, radarr, prowlarr)
arr_set_login() {
    i=0
    until key=$(sed -n 's:.*<ApiKey>\(.*\)</ApiKey>.*:\1:p' "$3" 2>/dev/null) && [ -n "$key" ]; do
        i=$((i + 1)); [ $i -ge 90 ] && { echo "no ApiKey in $3" >&2; exit 1; }; sleep 1
    done
    url="http://localhost:$1/api/$2/config/host"
    wait_http "$url?apikey=$key"
    curl -sf "$url?apikey=$key" \
        | jq --arg p "$4" '.authenticationMethod="forms" | .authenticationRequired="enabled"
                           | .username="admin" | .password=$p | .passwordConfirmation=$p' \
        | curl -sf -o /dev/null -X PUT -H 'Content-Type: application/json' --data-binary @- \
              "$url/$(curl -sf "$url?apikey=$key" | jq .id)?apikey=$key"
    echo "login set: admin"
}

# Callers set APP_DIR, NAME, IMAGE, and QUADLET_DIR before invoking these helpers.
link_quadlet() {
    [ -f "$APP_DIR/$NAME.container" ] || { echo "Missing $APP_DIR/$NAME.container" >&2; return 1; }
    if [ -e "$QUADLET_DIR/$NAME.container" ] || [ -L "$QUADLET_DIR/$NAME.container" ]; then
        if [ ! -L "$QUADLET_DIR/$NAME.container" ] || [ "$(readlink "$QUADLET_DIR/$NAME.container")" != "$APP_DIR/$NAME.container" ]; then
            echo "Preserving conflicting $QUADLET_DIR/$NAME.container; review it before installing." >&2
            return 1
        fi
    fi
    mkdir -p "$QUADLET_DIR"
    if grep -qx 'Network=media.network' "$APP_DIR/$NAME.container"; then
        network_source="$(cd "$APP_DIR/.." && pwd)/media.network"
        network_link="$QUADLET_DIR/media.network"
        [ -f "$network_source" ] || { echo "Missing $network_source" >&2; return 1; }
        if [ -e "$network_link" ] || [ -L "$network_link" ]; then
            if [ ! -L "$network_link" ] || [ "$(readlink "$network_link")" != "$network_source" ]; then
                echo "Preserving conflicting $network_link; review it before installing." >&2
                return 1
            fi
        else
            ln -s "$network_source" "$network_link"
        fi
    fi
    ln -sf "$APP_DIR/$NAME.container" "$QUADLET_DIR/$NAME.container"
    systemctl --user daemon-reload
}

install_app() {
    podman pull "$IMAGE"
    link_quadlet
    systemctl --user start "$NAME"
}

update_app() {
    podman pull "$IMAGE"
    link_quadlet
    systemctl --user restart "$NAME"
}

remove_app() {
    systemctl --user stop "$NAME" 2>/dev/null || true
    systemctl --user disable "$NAME" 2>/dev/null || true
    rm -f "$QUADLET_DIR/$NAME.container"
    systemctl --user daemon-reload
    podman rm -f "$NAME" 2>/dev/null || true
}
