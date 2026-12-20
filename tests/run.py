#!/usr/bin/env python3
"""Run repository checks without applying host configuration."""
import importlib.util
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
if os.geteuid() == 0:
    raise SystemExit('Run tests as your normal user, without sudo.')

failed = []
skipped = []
passed = 0

def run(command, label):
    global passed
    print(f'CHECK: {label}', flush=True)
    try:
        result = subprocess.run(command, cwd=root, stdin=subprocess.DEVNULL, timeout=60)
        if result.returncode:
            failed.append(label)
        else:
            passed += 1
    except subprocess.TimeoutExpired:
        print(f'FAIL: {label} timed out', flush=True)
        failed.append(label)

linux_tests = {'test-syscheck.py', 'test-syscheck-detection.py', 'test-export-mount.py', 'test-app-manager.py'}
tests = sorted((root / 'tests').glob('test-*.py'))
tests += sorted((root / 'tests').glob('test-*.cjs'))
tests += sorted((root / 'apps').glob('*/test-*.cjs'))
for test in tests:
    reason = ''
    interpreter = sys.executable if test.suffix == '.py' else shutil.which('node')
    if test.name in linux_tests and sys.platform != 'linux':
        reason = 'Linux-specific checks'
    elif test.name == 'test-clean-failed-merges.py' and importlib.util.find_spec('portage') is None:
        reason = 'Gentoo Portage Python module not installed'
    elif test.name == 'test-kill-port.py' and not shutil.which('lsof'):
        reason = 'lsof not installed'
    elif test.name == 'test-mldonkey-webui.py' and not shutil.which('node'):
        reason = 'Node.js not installed'
    elif not interpreter:
        reason = 'Node.js not installed'
    label = str(test.relative_to(root))
    if reason:
        print(f'SKIP: {label}: {reason}', flush=True)
        skipped.append(label)
    else:
        run([interpreter, str(test)], label)

files = subprocess.check_output(['git', 'ls-files', '-z'], cwd=root).decode().split('\0')
for name in files:
    file = root / name
    if not name or file.is_symlink() or not file.is_file():
        continue
    with file.open('rb') as stream:
        first = stream.readline(200).decode(errors='replace')
    match = re.match(r'^#!.*(?:/|\s)(bash|sh|zsh)(?:\s|$)', first)
    if match:
        shell = match[1]
        if shutil.which(shell):
            run([shell, '-n', name], f'syntax {name}')
        else:
            print(f'SKIP: syntax {name}: {shell} not installed', flush=True)
            skipped.append(name)

print(f'Checks: {passed} passed, {len(skipped)} skipped, {len(failed)} failed')
if failed:
    print('Failed: ' + ', '.join(failed))
raise SystemExit(bool(failed))
