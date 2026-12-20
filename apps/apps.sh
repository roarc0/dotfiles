#!/usr/bin/env bash
# Manage this checkout's user services; apps.status is a snapshot, not configuration.
set -euo pipefail
apps_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
. "$apps_dir/../lib/shell.sh"
require_os Linux || exit 1
require_commands systemctl flock awk mktemp || exit 1
[[ $(id -u) != 0 ]] || { echo 'Run as your normal user, without sudo.' >&2; exit 1; }
cyan='' bold=''
if [[ -t 1 && ${TERM:-dumb} != dumb && ! -v NO_COLOR ]]; then
    cyan=$'\033[36m' bold=$'\033[1m'
else
    GOOD='' WARN='' BAD='' NORMAL=''
fi

usage() {
    echo "Usage: $0 {status|update|restart|serve} [APP ...]"
    echo "       $0 {enable|disable} APP ..."
    echo 'update pulls/restarts enabled containers; restart includes enabled native services.'
    echo 'enable starts at login and now; disable stops without deleting app data.'
    echo 'serve publishes running loopback-only web apps over Tailscale HTTPS (uses sudo).'
}
action=${1:-status}
[[ $# == 0 ]] || shift
case $action in
    -h|--help|help) usage; exit 0 ;;
    status|update|restart) ;;
    serve) require_commands tailscale jq sudo || exit 1 ;;
    enable|disable) [[ $# != 0 ]] || { usage >&2; exit 2; } ;;
    *) usage >&2; exit 2 ;;
esac

all_apps=()
for source in "$apps_dir"/*/*.container; do
    name=${source##*/}
    all_apps+=("${name%.container}")
done
selected=("$@")
[[ ${#selected[@]} != 0 ]] || selected=("${all_apps[@]}")
for name in "${selected[@]}"; do
    [[ $name =~ ^[a-z][a-z0-9-]*$ && -f $apps_dir/$name/$name.container ]] || {
        echo "Unknown app: $name" >&2; exit 2;
    }
done

# Lock the directory so atomic snapshot replacement cannot change the lock inode.
exec 9<"$apps_dir"
flock -n 9 || { echo 'Another apps.sh command is running.' >&2; exit 1; }
quadlet_dir="$HOME/.config/containers/systemd"
status_file="$apps_dir/apps.status"
declare -A updated=() available=()
if [[ -f $status_file ]]; then
    while read -r name manager enabled state timestamp rest; do
        [[ $name =~ ^[a-z][a-z0-9-]*$ ]] || continue
        updated[$name]=$timestamp
    done < "$status_file"
fi

inspect_app() {
    local name=$1 details key value fragment='' unit_state=''
    manager=quadlet enabled=no state=inactive cgroup=''
    details=$(systemctl --user show "$name.service" -p FragmentPath -p UnitFileState -p ActiveState -p ControlGroup) || return
    while IFS='=' read -r key value; do
        case $key in
            FragmentPath) fragment=$value ;;
            UnitFileState) unit_state=$value ;;
            ActiveState) state=$value ;;
            ControlGroup) cgroup=$value ;;
        esac
    done <<< "$details"
    if [[ -e $quadlet_dir/$name.container || -L $quadlet_dir/$name.container ]]; then
        if [[ -L $quadlet_dir/$name.container && $(readlink "$quadlet_dir/$name.container") == "$apps_dir/$name/$name.container" ]]; then
            enabled=yes
        else
            manager=conflict
        fi
    elif [[ -n $fragment ]]; then
        case $fragment in
            */generator*/*) manager=conflict ;;
            *) manager=native
               [[ $unit_state != enabled && $unit_state != enabled-runtime ]] || enabled=yes ;;
        esac
    fi
}

check_updates() {
    local report name result
    echo 'Checking container registries (read-only, up to 45 seconds)...' >&2
    if ! command -v podman >/dev/null || ! command -v timeout >/dev/null; then
        echo 'Update availability unknown: podman and timeout are required.' >&2
        return
    fi
    if report=$(timeout 45 podman auto-update --dry-run --format '{{.ContainerName}} {{.Updated}}'); then
        while read -r name result; do
            [[ $name =~ ^[a-z][a-z0-9-]*$ ]] || continue
            case $result in
                pending) available[$name]=available ;;
                false) available[$name]=current ;;
                *) available[$name]=unknown ;;
            esac
        done <<< "$report"
    else
        echo 'Registry check failed/timed out; update availability is unknown.' >&2
    fi
}

direct_url() {
    local name=$1 ports=$2 remote_host=$3 port scheme=http path=/ endpoint address
    # shortcut: web endpoints use repository defaults; update this list if those settings change.
    case $name in
        dashboard) port=8080 ;;
        homeassistant) port=8123 ;;
        jellyfin) port=8096 ;;
        mldonkey) port=4081 ;;
        portainer) port=9443; scheme=https ;;
        prowlarr) port=9696 ;;
        radarr) port=7878 ;;
        sonarr) port=8989 ;;
        syncthing) port=8384 ;;
        transmission) port=9091; path=/transmission/web/ ;;
        *) return ;;
    esac
    local -a endpoints
    IFS=, read -r -a endpoints <<< "$ports"
    for endpoint in "${endpoints[@]}"; do
        [[ $endpoint == *":$port/tcp" ]] || continue
        address=${endpoint%:$port/tcp}
        case $address in
            '0.0.0.0'|'*'|'[::]') address=$remote_host ;;
        esac
        printf '%s://%s:%s%s' "$scheme" "$address" "$port" "$path"
        return
    done
}

# Loopback-only web apps get Tailscale HTTPS: "<https port> <local port>".
serve_ports() {
    case $1 in
        dashboard) echo '443 8080' ;;
        mldonkey) echo '4081 4081' ;;
        sonarr) echo '8989 8989' ;;
        *) return 1 ;;
    esac
}

serve_app() {
    local name=$1 https local_port target host
    read -r https local_port < <(serve_ports "$name") || {
        echo "$name: no Tailscale HTTPS mapping; skipped."; return 0; }
    [[ $state == active ]] || { echo "$name: not running; skipped."; return 0; }
    target=http://127.0.0.1:$local_port
    host=$(tailscale status --json | jq -er '
        select(.BackendState == "Running") | .Self.DNSName | rtrimstr(".")') || {
        echo 'Tailscale is not connected.' >&2; return 1; }
    # Never replace another target on this port; check before asking for sudo.
    tailscale serve status --json | jq -e --arg key "$host:$https" --arg port "$https" --arg target "$target" '
        (.Web[$key].Handlers["/"] // null) as $handler | (.TCP[$port] // null) as $tcp |
        ($handler == null or $handler == {Proxy: $target}) and ($tcp == null or $tcp == {HTTPS: true})
    ' >/dev/null || { echo "$name: HTTPS :$https already serves another target; preserving it." >&2; return 1; }
    sudo tailscale serve --bg --yes --https="$https" "$target"
}

snapshot() {
    local name tmp sockets serve='' ports urls update target url remote_host=''
    sockets=$(ss -H -lntu --cgroup 2>/dev/null) || sockets=''
    if command -v tailscale >/dev/null && command -v jq >/dev/null; then
        remote_host=$(tailscale status --json 2>/dev/null | jq -r '
            if .BackendState == "Running" then .Self.DNSName // "" | rtrimstr(".") else "" end') || remote_host=''
        serve=$(tailscale serve status --json 2>/dev/null | jq -r '
            . as $config | .Web // {} | to_entries[] | .key as $host |
            (if $config.TCP[($host | split(":") | last)].HTTPS then "https://" else "http://" end) as $scheme |
            .value.Handlers | to_entries[] | select(.value.Proxy) |
            [.value.Proxy, ($scheme + $host + .key)] | @tsv') || serve=''
    fi
    tmp=$(mktemp "$status_file.XXXXXX") || return
    printf '# APP MANAGER ENABLED STATE LAST_SUCCESSFUL_UPDATE_UTC UPDATE LISTENERS WEB_URLS\n' > "$tmp"
    for name in "${all_apps[@]}"; do
        if ! inspect_app "$name"; then rm -f "$tmp"; return 1; fi
        update=unknown ports='' urls=''
        if [[ $manager == native ]]; then update=OS-package
        elif [[ $state != active ]]; then update=not-running
        else update=${available[$name]:-unknown}; fi
        if [[ -n $cgroup ]]; then
            ports=$(awk -v group="cgroup:$cgroup" '
                $7 == group || index($7, group "/") == 1 {
                    printf "%s%s/%s", sep, $5, $1; sep=",";
                }' <<< "$sockets")
        fi
        while read -r target url; do
            target=${target#http://}
            [[ -n $target && ",$ports," == *",$target/tcp,"* ]] || continue
            urls+="${urls:+,}$url"
        done <<< "$serve"
        if [[ -z $urls && $state == active ]]; then
            urls=$(direct_url "$name" "$ports" "${remote_host:-127.0.0.1}")
        fi
        printf '%s %s %s %s %s %s %s %s\n' "$name" "$manager" "$enabled" "$state" \
            "${updated[$name]:--}" "$update" "${ports:--}" "${urls:--}" >> "$tmp"
    done
    chmod 644 "$tmp"
    mv -f "$tmp" "$status_file"
}

apply_action() {
    local name=$1
    inspect_app "$name" || return
    [[ $manager != conflict ]] || { echo "$name: conflicting service/Quadlet; preserving it." >&2; return 1; }
    case $action in
        enable)
            if [[ $manager == native ]]; then
                systemctl --user enable --now "$name.service"
            else
                # Existing apps only need starting; first installs keep their onboarding.
                if [[ $enabled == yes ]]; then
                    systemctl --user start "$name.service"
                else
                    sh "$apps_dir/$name/run.sh" install
                fi
            fi
            ;;
        disable)
            if [[ $manager == native ]]; then
                systemctl --user disable --now "$name.service"
            elif [[ $enabled == yes ]]; then
                systemctl --user stop "$name.service" || return
                rm -- "$quadlet_dir/$name.container" || return
                systemctl --user daemon-reload
            fi
            ;;
        serve) serve_app "$name" ;;
        update|restart)
            if [[ $enabled != yes ]]; then
                echo "$name: disabled; skipped."
                return 0
            fi
            if [[ $action == restart ]]; then
                systemctl --user restart "$name.service"
            elif [[ $manager == native ]]; then
                echo "$name: native service; update with the OS package manager (skipped)."
            else
                sh "$apps_dir/$name/run.sh" update || return
                updated[$name]=$(date -u +%Y-%m-%dT%H:%M:%SZ)
            fi
            ;;
    esac
}

failed=0
if [[ $action != status ]]; then
    for name in "${selected[@]}"; do
        printf '%s==> %s %s%s\n' "$cyan" "$action" "$name" "$NORMAL"
        if ! apply_action "$name"; then
            printf '%s%s: %s failed.%s\n' "$BAD" "$name" "$action" "$NORMAL" >&2
            echo "Details: journalctl --user-unit=$name.service -n 30 --no-pager" >&2
            failed=1
        fi
        snapshot || exit 1
    done
else
    check_updates
    snapshot
fi
printf '\n%s%-16s %-10s %-8s %-12s %-13s %s%s\n' "$bold" APP MANAGER ENABLED STATE UPDATE LAST_UPDATE_UTC "$NORMAL"
for name in "${selected[@]}"; do
    awk -v app="$name" -v green="$GOOD" -v yellow="$WARN" -v red="$BAD" -v cyan="$cyan" -v reset="$NORMAL" '
    $1 == app {
        state_color=($4 == "active" ? green : ($4 == "failed" ? red : yellow));
        update_color=($6 == "current" ? green : yellow);
        printf "%-16s %s%-10s%s %s%-8s%s %s%-12s%s %s%-13s%s %s\n", \
            $1, ($2 == "conflict" ? red : ""), $2, reset, ($3 == "yes" ? green : yellow), $3, reset, \
            state_color, $4, reset, update_color, $6, reset, $5;
        if ($7 != "-") {
            count=split($7, ports, ","); line="  Listening: ";
            for (i=1; i<=count; i++) {
                if (length(line) + length(ports[i]) > 105) { print line; line="             "; }
                line=line ports[i] (i<count ? ", " : "");
            }
            print line;
        }
        if ($8 != "-") printf "  URL: %s%s%s\n", cyan, $8, reset;
    }' "$status_file"
done
echo 'STATE is systemd state; listeners/URLs do not prove application health. Unknown updates are not confirmed current.'
exit "$failed"
