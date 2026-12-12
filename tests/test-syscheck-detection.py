#!/usr/bin/env python3
"""Regression checks for absent devices, missing access, and empty faillock tallies."""
from pathlib import Path
import os
import subprocess
import tempfile

script = (Path(__file__).resolve().parents[1] / 'os' / 'linux' / 'bin' / 'syscheck').read_text()
functions = script[script.index('check_encrypted_discards() {'):script.index('check_disk() {')]
functions += script[script.index('check_faillock() {'):script.index('check_security() {')]
harness = r'''
set -euo pipefail
FIX=${TEST_FIX:-false}
FIXED=0
GREEN= NC=
ok() { echo "OK: $*"; }
info() { echo "INFO: $*"; }
warn() { echo "WARN: $*"; }
bad() { echo "BAD: $*"; }
fix_msg() { echo 'FIX AVAILABLE'; }
whoami() { echo test-user; }
lsblk() {
    if [[ "$1" == --inverse ]]; then
        case "$TEST_CASE" in
            hdd) printf 'crypt 0\npart 0\ndisk 0\n' ;;
            *) printf 'crypt 0\npart 0\ndisk 2147483648\n' ;;
        esac
    else
        case "$TEST_CASE" in
            no-crypt) printf '/dev/nvme0n1 disk\n/dev/sda1 part\n' ;;
            *) printf '/dev/mapper/encrypted crypt\n' ;;
        esac
    fi
}
dmsetup() {
    echo 'DMSETUP CALLED' >> "$TEST_LOG"
    case "$TEST_CASE" in
        encrypted-unreadable) return 1 ;;
        encrypted-enabled) echo 'crypt parameters allow_discards' ;;
        *) echo 'crypt parameters' ;;
    esac
}
lvs() {
    case "$TEST_CASE" in
        no-lvm) printf '  \n' ;;
        lvm-unreadable) return 1 ;;
        *) echo 'volume' ;;
    esac
}
lvmconfig() {
    case "$TEST_CASE" in
        lvm-enabled) echo ' issue_discards=1' ;;
        lvm-config-unreadable) return 1 ;;
        *) echo ' issue_discards=0' ;;
    esac
}
faillock() {
    [[ "$2" == test-user ]]
    if [[ "${3:-}" == --reset ]]; then
        echo 'RESET CALLED' >> "$TEST_LOG"
        [[ "$TEST_CASE" != reset-failed ]]
        return
    fi
    [[ "$TEST_CASE" != faillock-unreadable ]] || return 1
    printf 'test-user:\nWhen                Type  Source                                           Valid\n'
    case "$TEST_CASE" in
        faillock-valid|reset-failed)
            printf '2026-12-12 12:00:00 TTY tty1 V\n2026-12-12 12:01:00 TTY tty1 V\n' ;;
        faillock-invalid) printf '2026-12-12 12:00:00 TTY tty1 I\n' ;;
    esac
}
'''
cases = {
    'check_encrypted_discards': {
        'no-crypt': '',
        'hdd': 'backing disk does not support discard',
        'encrypted-enabled': 'encrypted mapping permits discard',
        'encrypted-blocked': 'encrypted mapping blocks discard',
        'encrypted-unreadable': 'cannot read discard configuration',
    },
    'check_lvm_discards': {
        'no-lvm': '',
        'lvm-enabled': 'LVM: issue_discards = 1',
        'lvm-disabled': 'LVM: issue_discards not enabled',
        'lvm-unreadable': 'Cannot inspect LVM volumes',
        'lvm-config-unreadable': 'Cannot read effective LVM',
    },
    'check_faillock': {
        'faillock-empty': 'no valid faillock failure records',
        'faillock-invalid': 'no valid faillock failure records',
        'faillock-valid': '2 valid faillock failure records',
        'faillock-unreadable': 'cannot read faillock records',
        'reset-failed': '2 valid faillock failure records',
    },
}
with tempfile.TemporaryDirectory() as directory:
    log = Path(directory) / 'calls'
    for function, scenarios in cases.items():
        for scenario, expected in scenarios.items():
            for fix in ['false', 'true']:
                log.write_text('')
                result = subprocess.run(['bash'], input=harness + functions + f'\n{function}\necho "FIXED=$FIXED"\n',
                                        env=dict(os.environ, TEST_CASE=scenario, TEST_FIX=fix, TEST_LOG=str(log)),
                                        text=True, capture_output=True, timeout=5)
                assert result.returncode == 0, (scenario, result.stderr, result.stdout)
                assert expected in result.stdout, (scenario, result.stdout)
                resets = scenario in ['faillock-valid', 'reset-failed'] and fix == 'true'
                assert ('RESET CALLED' in log.read_text()) == resets, (scenario, result.stderr)
                fixed = scenario == 'faillock-valid' and fix == 'true'
                assert f'FIXED={int(fixed)}' in result.stdout, result.stdout
                if scenario in ['no-crypt', 'no-lvm']:
                    assert result.stdout == 'FIXED=0\n', result.stdout
                if scenario in ['no-crypt', 'hdd']:
                    assert 'DMSETUP CALLED' not in log.read_text()
                if scenario == 'reset-failed' and fix == 'true':
                    assert 'could not clear' in result.stdout and '→ cleared' not in result.stdout
                assert 'Account locked' not in result.stdout
print('PASS: discard detection and faillock records; empty tallies never reset; failures never count as fixed')
