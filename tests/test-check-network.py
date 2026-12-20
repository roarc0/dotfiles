#!/usr/bin/env python3
"""Check that check-network tests every Tailscale Serve HTTPS address and never changes Serve."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

script = Path(__file__).resolve().parents[1] / "os" / "linux" / "setup" / "system" / "check-network.sh"
hostname = "test.example.ts.net"
serve = {"TCP": {"443": {"HTTPS": True}, "8443": {"HTTPS": True}, "2222": {"TCPForward": "127.0.0.1:22"}},
         "Web": {hostname + ":443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:1111"}}},
                 hostname + ":8443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:2222"}}}}}

with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    log = work / "calls"
    logger = "#!/bin/sh\nprintf '%s %s\\n' \"$(basename \"$0\")\" \"$*\" >> \"$TEST_LOG\"\n"
    commands = {
        "tailscale": logger + """exec python3 -c '
import json, os, sys
args = sys.argv[1:]
if args == ["status", "--json"]:
    print(json.dumps({"BackendState": "Running", "Self": {"DNSName": "test.example.ts.net."}}))
elif args == ["ip", "-4"]:
    print("100.64.0.1")
elif args == ["serve", "status", "--json"]:
    print(os.environ["TEST_SERVE_CONFIG"])
elif args == ["serve", "status"]:
    pass
else:
    raise SystemExit("Unexpected Tailscale command")
' "$@"
""",
        "curl": logger + "exit 0\n",
        "sudo": logger + "exit 0\n",
        "systemctl": "#!/bin/sh\nexit 0\n",
        "resolvectl": "#!/bin/sh\nexit 0\n",
        "nmcli": "#!/bin/sh\nexit 0\n",
        "uname": "#!/bin/sh\necho Linux\n",
    }
    for name, content in commands.items():
        command = work / name
        command.write_text(content)
        command.chmod(0o755)

    env = dict(os.environ, PATH=f"{work}:{os.environ['PATH']}", TEST_LOG=str(log),
               TEST_SERVE_CONFIG=json.dumps(serve), CHECK_NETWORK_BRIEF="1")
    for mode in ("--check", "--fix"):
        log.write_text("")
        result = subprocess.run([str(script), mode], env=env, capture_output=True, text=True, timeout=30)
        calls = log.read_text().splitlines()
        for url in (f"https://{hostname}:443/", f"https://{hostname}:8443/"):
            assert f"OK: Tailscale Serve {url} answers" in result.stdout, (mode, result)
            assert any(c.startswith("curl ") and c.endswith(url) for c in calls), (mode, calls)
        assert not any(":2222" in c for c in calls if c.startswith("curl ")), "TCP forwards are not HTTPS"
        assert not any("serve --" in c or "serve --bg" in c for c in calls), "check-network must not change Serve"
        assert ("sudo -v" in calls) == (mode == "--fix"), (mode, calls)

print("PASS: every Serve HTTPS address is checked; check-network never changes Serve; --check needs no sudo")
