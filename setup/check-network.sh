#!/usr/bin/env bash
set -euo pipefail

case "${1:---check}" in
    --check|--fix) mode="${1:---check}" ;;
    *) echo "Usage: $0 [--check|--fix]" >&2; exit 2 ;;
esac
[ "$#" -le 1 ] || { echo "Expected at most one argument" >&2; exit 2; }

for cmd in tailscale systemctl resolvectl nmcli python3 curl readlink; do
    command -v "$cmd" >/dev/null || { echo "Missing command: $cmd" >&2; exit 1; }
done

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
target=http://127.0.0.1:8989

if [ "$mode" = --fix ]; then
    echo "Repair system DNS if needed, make Chrome use it, and enable Sonarr HTTPS."
    echo "Chrome Enhanced Protection and VPN profiles are left intact."
    curl --fail --silent --show-error --max-time 10 --output /dev/null "$target"
    # Do not replace an unrelated service already using the HTTPS root path.
    tailscale serve status --json | python3 -c '
import json, sys
s = json.load(sys.stdin)
handler = s.get("Web", {}).get(sys.argv[1] + ":443", {}).get("Handlers", {}).get("/")
assert handler is None or handler == {"Proxy": sys.argv[2]}, "HTTPS / already serves another target"
tcp = s.get("TCP", {}).get("443")
assert tcp is None or tcp == {"HTTPS": True}, "Port 443 already has another forwarding rule"
' "$ts_host" "$target"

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
    sudo tailscale serve --bg --yes --https=443 "$target"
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
check "Sonarr responds locally" curl --fail --silent --show-error --max-time 10 --output /dev/null "$target"
# Initial ACME certificate issuance can take longer than a normal TLS handshake.
check "Sonarr HTTPS certificate and response" curl --fail --silent --show-error --location --proto-redir '=https' \
    --retry 2 --retry-all-errors --retry-delay 2 --retry-max-time 120 --connect-timeout 45 --max-time 60 \
    --output /dev/null "https://$ts_host/"

echo "Active connections (inactive VPNs are not connected by this check):"
nmcli -f NAME,TYPE,DEVICE connection show --active
resolvectl status
tailscale serve status
printf '\nSonarr URL: https://%s/\n' "$ts_host"
if [ "$failed" -ne 0 ]; then
    echo "Checks failed. Run $0 --fix, then reload Chrome policies and check again." >&2
fi
exit "$failed"
