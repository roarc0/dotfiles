#!/usr/bin/env python3
"""Check that HTTPS conflicts stop the setup before it requests sudo."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

script = Path(__file__).resolve().parents[1] / "os" / "linux" / "setup" / "system" / "check-network.sh"
hostname = "test.example.ts.net"

with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    commands = {
        "tailscale": """#!/usr/bin/env python3
import json, os, sys
if sys.argv[1:] == ['status', '--json']:
    print(json.dumps({'BackendState': 'Running', 'Self': {'DNSName': 'test.example.ts.net.'}}))
elif sys.argv[1:] == ['ip', '-4']:
    print('100.64.0.1')
elif sys.argv[1:] == ['serve', 'status', '--json']:
    print(os.environ['TEST_SERVE_CONFIG'])
else:
    raise SystemExit('Unexpected Tailscale command')
""",
        "curl": "#!/bin/sh\nexit 0\n",
        "sudo": "#!/bin/sh\nprintf '%s\\n' \"$*\" >> \"$TEST_SUDO_LOG\"\nexit 77\n",
        "systemctl": "#!/bin/sh\nexit 98\n",
        "resolvectl": "#!/bin/sh\nexit 98\n",
        "uname": "#!/bin/sh\necho Linux\n",
        "nmcli": "#!/bin/sh\nexit 98\n",
    }
    for name, content in commands.items():
        command = work / name
        command.write_text(content)
        command.chmod(0o755)

    cases = [
        ({}, True),
        ({"TCP": {"443": {"HTTPS": True}}, "Web": {hostname + ":443": {
            "Handlers": {"/": {"Proxy": "http://127.0.0.1:8080"}}}}}, True),
        ({"TCP": {"443": {"HTTPS": True}}, "Web": {hostname + ":443": {
            "Handlers": {"/": {"Proxy": "http://127.0.0.1:8989"}}}}}, True),
        ({"Web": {hostname + ":443": {"Handlers": {
            "/": {"Proxy": "http://127.0.0.1:8123"}}}}}, False),
        ({"TCP": {"443": {"TCPForward": "127.0.0.1:8443"}}}, False),
        ({"Web": {hostname + ":8989": {"Handlers": {
            "/": {"Proxy": "http://127.0.0.1:8123"}}}}}, False),
        ({"TCP": {"4081": {"TCPForward": "127.0.0.1:8443"}}}, False),
    ]
    for config, reaches_sudo in cases:
        log = work / "sudo.log"
        log.unlink(missing_ok=True)
        env = dict(os.environ, PATH=f"{work}:{os.environ['PATH']}",
                   TEST_SERVE_CONFIG=json.dumps(config), TEST_SUDO_LOG=str(log))
        result = subprocess.run([str(script), "--fix"], env=env, capture_output=True, timeout=10)
        assert (result.returncode == 77) == reaches_sudo, result.stderr.decode()
        assert log.exists() == reaches_sudo
        if reaches_sudo:
            assert log.read_text() == "-v\n", "Unexpected privileged action"

print("PASS: fresh/repeated setup reaches authentication; conflicting HTTPS services are preserved")
