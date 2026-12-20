#!/usr/bin/env bash

repo_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE:-$0}")/../../../.." && pwd)
. "$repo_dir/lib/shell.sh"
require_os Linux || exit 1
require_commands tailscale systemctl resolvectl nmcli python3 curl readlink || exit 1
set -euo pipefail

case "${1:---check}" in
    --check|--fix) mode="${1:---check}" ;;
    *) echo "Usage: $0 [--check|--fix]" >&2; exit 2 ;;
esac
[ "$#" -le 1 ] || { echo "Expected at most one argument" >&2; exit 2; }


ts_host=$(tailscale status --json | python3 -c '
import json, re, sys
s = json.load(sys.stdin)
assert s.get("BackendState") == "Running", "Connect Tailscale first"
name = s["Self"]["DNSName"].rstrip(".")
assert re.fullmatch(r"[a-z0-9][a-z0-9.-]*\.ts\.net", name), "Missing Tailscale DNS name"
print(name)
')
ts_ip=$(tailscale ip -4)
policy=/etc/opt/chrome/policies/managed/90-env-system-dns.json
target=http://127.0.0.1:8080
sonarr=http://127.0.0.1:8989

if [ "$mode" = --fix ]; then
    require_commands sudo cmp install mktemp || exit 1
    echo "Repair system DNS if needed and enable the dashboard and service HTTPS links."
    echo "Chrome Enhanced Protection and VPN profiles are left intact."

    sudo -v
    sudo systemctl enable --now systemd-resolved tailscaled
    if [ "$(readlink -f /etc/resolv.conf)" != /run/systemd/resolve/stub-resolv.conf ]; then
        if [ -e /etc/resolv.conf ] || [ -L /etc/resolv.conf ]; then
            sudo cp -a /etc/resolv.conf "/etc/resolv.conf.before-env-$(date +%Y%m%d%H%M%S)"
        fi
        sudo ln -sfn /run/systemd/resolve/stub-resolv.conf /etc/resolv.conf
        sudo nmcli general reload dns-full
    fi
    sudo tailscale set --accept-dns=true

    tmp=$(mktemp -d)
    trap 'rm -rf "$tmp"' EXIT
    printf '{"DnsOverHttpsMode":"off"}\n' > "$tmp/chrome.json"
    if ! sudo cmp -s "$tmp/chrome.json" "$policy"; then
        sudo install -D --backup=numbered -m 644 "$tmp/chrome.json" "$policy"
    fi
    sudo resolvectl flush-caches

    # Set up Tailscale HTTPS proxies for running services only.
    # Allow migrating our old Sonarr landing page, but preserve unrelated services.
    tailscale serve status --json | python3 -c '
import json, sys
s = json.load(sys.stdin)
for port, targets in [(443, [sys.argv[2], "http://127.0.0.1:8989"]),
                      (8989, ["http://127.0.0.1:8989"]), (4081, ["http://127.0.0.1:4081"])]:
    handler = s.get("Web", {}).get(f"{sys.argv[1]}:{port}", {}).get("Handlers", {}).get("/")
    assert handler is None or handler in [{"Proxy": t} for t in targets], f"HTTPS :{port} already serves another target"
    tcp = s.get("TCP", {}).get(str(port))
    assert tcp is None or tcp == {"HTTPS": True}, f"Port {port} already has another forwarding rule"
' "$ts_host" "$target"
    if curl --fail --silent --max-time 5 --output /dev/null "$target"; then
        sudo tailscale serve --bg --yes --https=443 "$target"
    else
        echo "Skipping dashboard HTTPS proxy (not running on :8080)"
    fi
    if curl --fail --silent --max-time 5 --output /dev/null "$sonarr"; then
        systemctl --user daemon-reload
        systemctl --user restart sonarr
        sudo tailscale serve --bg --yes --https=8989 "$sonarr"
    else
        echo "Skipping Sonarr HTTPS proxy (not running on :8989)"
    fi
    if curl --fail --silent --max-time 5 --output /dev/null http://127.0.0.1:4081; then
        sudo tailscale serve --bg --yes --https=4081 http://127.0.0.1:4081
    else
        echo "Skipping MLDonkey HTTPS proxy (not running on :4081)"
    fi
    echo "In Chrome, open chrome://policy and Reload policies; DnsOverHttpsMode should be off."
    echo "This local policy makes Chrome show 'Managed by your organization'."
fi

failed=0
check() {
    local label=$1
    shift
    if "$@"; then
        printf 'OK: %s\n' "$label"
    else
        printf 'FAIL: %s\n' "$label" >&2
        failed=1
    fi
}

check "resolv.conf uses systemd-resolved" test "$(readlink -f /etc/resolv.conf)" = /run/systemd/resolve/stub-resolv.conf
check "DNS and Tailscale services running" systemctl is-active --quiet systemd-resolved tailscaled
check "DNS and Tailscale start at boot" systemctl is-enabled --quiet systemd-resolved tailscaled
check "Tailscale hostname resolves to this machine" python3 -c '
import socket, sys
addresses = {r[4][0] for r in socket.getaddrinfo(sys.argv[1], None, socket.AF_INET)}
assert sys.argv[2] in addresses, "Hostname resolves to unexpected addresses"
' "$ts_host" "$ts_ip"
check "Public DNS resolves" resolvectl query example.com
check "Chrome uses system DNS" python3 -c '
import json, sys
with open(sys.argv[1]) as f:
    assert json.load(f) == {"DnsOverHttpsMode": "off"}, "Unexpected Chrome DNS policy"
' "$policy"
check "Dashboard responds locally" curl --fail --silent --show-error --max-time 10 --output /dev/null "$target"
check "Sonarr responds locally" curl --fail --silent --show-error --max-time 10 --output /dev/null "$sonarr"
# Initial ACME certificate issuance can take longer than a normal TLS handshake.
dashboard_https() {
    local page
    page=$(curl --fail --silent --show-error --location --proto-redir '=https' \
        --retry 2 --retry-all-errors --retry-delay 2 --retry-max-time 120 --connect-timeout 45 --max-time 60 \
        "https://$ts_host/") || return 1
    [[ "$page" == *'<title>Pulse · Services</title>'* ]]
}
check "Dashboard HTTPS certificate and page" dashboard_https
check "Sonarr HTTPS certificate and login" curl --fail --silent --show-error --location --proto-redir '=https' \
    --retry 2 --retry-all-errors --retry-delay 2 --retry-max-time 120 --connect-timeout 45 --max-time 60 \
    --output /dev/null "https://$ts_host:8989/"

echo "Active connections (inactive VPNs are not connected by this check):"
nmcli -f NAME,TYPE,DEVICE connection show --active
resolvectl status
tailscale serve status
printf '\nDashboard: https://%s/\nSonarr: https://%s:8989/\n' "$ts_host" "$ts_host"
if [ "$failed" -ne 0 ]; then
    echo "Checks failed. Run $0 --fix, then reload Chrome policies and check again." >&2
fi
exit "$failed"
