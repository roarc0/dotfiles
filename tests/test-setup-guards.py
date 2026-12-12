#!/usr/bin/env python3
"""Reject unsuitable hosts before setup can download, elevate or mutate files."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
bash = shutil.which('bash')
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory).resolve()
    commands = work / 'commands'
    commands.mkdir()
    (commands / 'dirname').symlink_to(shutil.which('dirname'))
    uname = commands / 'uname'
    uname.write_text('#!/bin/sh\ncase "$1" in -s) echo "$TEST_OS";; -m) echo "$TEST_ARCH";; esac\n')
    uname.chmod(0o755)
    env = dict(os.environ, HOME=str(work), PATH=str(commands), TEST_OS='Linux', TEST_ARCH='x86_64')
    checked = 0
    scripts = list((root / 'setup').rglob('*.sh'))
    scripts += list((root / 'os').glob('*/setup/**/*.sh'))
    scripts += list((root / 'os/linux/bin').glob('btrfs-*'))
    scripts += list((root / 'os/linux/bin').glob('zfs-*'))
    scripts += list((root / 'os/unixlike/bin').glob('zfs-*'))
    for script in sorted(scripts):
        text = script.read_text()
        required = re.search(r'^require_commands (.+?) \|\| exit 1$', text, re.M)
        if not required: continue
        os_guard = re.search(r'^require_os (.+?) \|\| exit 1$', text, re.M)
        arch_guard = re.search(r'^require_arch (.+?) \|\| exit 1$', text, re.M)
        platform = os_guard[1].split()[0] if os_guard else 'Linux'
        arch = arch_guard[1].split()[0] if arch_guard else 'x86_64'
        def run(platform=platform, arch=arch):
            return subprocess.run([bash, str(script)], cwd=work,
                                  env=dict(env, TEST_OS=platform, TEST_ARCH=arch),
                                  capture_output=True, text=True, timeout=5)
        if os_guard:
            result = run(platform='UnsupportedOS')
            assert result.returncode and 'Supported operating systems:' in result.stderr, (script, result)
        if arch_guard:
            result = run(arch='unsupported-arch')
            assert result.returncode and 'Supported architectures:' in result.stderr, (script, result)
        tools = required[1].split()
        for name in tools[:-1]:
            tool = commands / name
            if tool.exists(): continue
            tool.write_text('#!/bin/sh\necho "UNEXPECTED EXECUTION" >&2\nexit 99\n')
            tool.chmod(0o755)
        result = run()
        assert result.returncode and f'Required command not found: {tools[-1]}' in result.stderr, (script, result)
        assert 'UNEXPECTED EXECUTION' not in result.stderr, (script, result)
        for name in tools[:-1]:
            if name not in ['dirname', 'uname']: (commands / name).unlink()
        checked += 1
    assert checked >= 40, checked
    for shell in ['sh', 'bash', 'zsh']:
        interpreter = shutil.which(shell)
        if not interpreter: continue
        result = subprocess.run([interpreter, '-c', '. "$1"; require_os Darwin Linux && '
                                 'require_arch arm64 x86_64 && require_commands dirname uname',
                                 shell, str(root / 'lib/shell.sh')], env=env,
                                capture_output=True, text=True, timeout=5)
        assert result.returncode == 0, (shell, result)
result = subprocess.run([sys.executable, '-c',
                         'import runpy, sys; sys.platform="darwin"; runpy.run_path(sys.argv[1])',
                         str(root / 'os/linux/setup/desktop/setup-folder-icons.py')],
                        capture_output=True, text=True, timeout=5)
assert result.returncode and 'Folder icon setup requires Linux' in result.stderr, result
print(f'PASS: {checked} setup entrypoints reject incompatible hosts or missing tools before changes')
