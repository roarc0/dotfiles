#!/usr/bin/env python3
"""Check export handling without mounting anything or reading the host fstab."""
from pathlib import Path
import os
import subprocess

script = (Path(__file__).resolve().parents[1] / 'os' / 'linux' / 'bin' / 'syscheck').read_text()
function = script[script.index('check_export_mount() {'):script.index('check_services() {')]
harness = r'''
set -euo pipefail
FIX=true
FIXED=0
nfs_changed=false
GREEN= RED= NC=
ok() { echo "OK: $*"; }
info() { echo "INFO: $*"; }
warn() { echo "WARN: $*"; }
bad() { echo "BAD: $*"; }
need_root() { return 0; }
fix_msg() { echo 'FIX SUGGESTED'; }
findmnt() {
    if [[ "$1" == --fstab ]]; then
        [[ "$SCENARIO" != directory ]] || return 1
        if [[ "$SCENARIO" == automatic ]]; then
            echo '/source bind'
        else
            echo '/source bind,noauto'
        fi
    else
        [[ "$SCENARIO" != locked && "$SCENARIO" != automatic ]]
    fi
}
stat() {
    [[ "$SCENARIO" != unreadable ]] || return 1
    if [[ "$SCENARIO" == wrong && "${@: -1}" == /tmp ]]; then
        echo '1:2'
    else
        echo '3:4'
    fi
}
mount() { echo 'MOUNT CALLED'; }
'''
for scenario in ['locked', 'correct', 'wrong', 'unreadable', 'automatic', 'directory']:
    result = subprocess.run(['bash'], input=harness + function + '\ncheck_export_mount /tmp\necho "FIXED=$FIXED CHANGED=$nfs_changed"\n',
                            env=dict(os.environ, SCENARIO=scenario), text=True, capture_output=True, timeout=5)
    assert result.returncode == 0, (scenario, result.stderr)
    out = result.stdout
    if scenario == 'automatic':
        assert 'MOUNT CALLED' in out and 'FIXED=1 CHANGED=true' in out, out
    else:
        assert 'MOUNT CALLED' not in out and 'FIXED=0 CHANGED=false' in out, out
    expected = {
        'locked': 'manual mount (noauto)',
        'correct': 'bind matches /source',
        'wrong': 'bind points to a different directory',
        'unreadable': 'cannot verify bind source',
        'automatic': 'mount not active',
        'directory': 'export directory exists',
    }
    assert expected[scenario] in out, out
print('PASS: manual mounts untouched, stale binds detected, automatic mount repairs preserved')
