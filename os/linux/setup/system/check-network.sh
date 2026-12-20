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

if [ "$mode" = --fix ]; then
    require_commands sudo cmp install mktemp || exit 1
    echo "Repair system DNS and Tailscale DNS if needed."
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
# Every HTTPS address Tailscale Serve publishes must answer; apps.sh serve sets them up.
serve_urls=$(tailscale serve status --json | python3 -c '
import json, sys
s = json.load(sys.stdin)
for host in s.get("Web") or {}:
    if (s.get("TCP") or {}).get(host.rsplit(":", 1)[1], {}).get("HTTPS"):
        print(f"https://{host}/")
') || serve_urls=''
# Initial ACME certificate issuance can take longer than a normal TLS handshake.
for url in $serve_urls; do
    check "Tailscale Serve $url answers" curl --fail --silent --show-error --location --proto-redir '=https' \
        --retry 2 --retry-all-errors --retry-delay 2 --retry-max-time 120 --connect-timeout 45 --max-time 60 \
        --output /dev/null "$url"
done

# syscheck sets CHECK_NETWORK_BRIEF=1 and only wants the OK/FAIL lines.
if [ "${CHECK_NETWORK_BRIEF:-}" != 1 ]; then
    echo "Active connections (inactive VPNs are not connected by this check):"
    nmcli -f NAME,TYPE,DEVICE connection show --active
    resolvectl status
    tailscale serve status
fi
if [ "$failed" -ne 0 ] && [ "${CHECK_NETWORK_BRIEF:-}" != 1 ]; then
    echo "Checks failed. Run $0 --fix, then reload Chrome policies and check again." >&2
fi
exit "$failed"
