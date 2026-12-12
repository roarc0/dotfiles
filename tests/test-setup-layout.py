#!/usr/bin/env python3
"""Check relocated entrypoints and exercise sibling calls without installing software."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
# Inspect tracked files only; test fixtures and deployed home links live outside the repo.
for name in subprocess.check_output(['git', 'ls-files', '-z'], cwd=root).decode().split('\0'):
    if name:
        assert not (root / name).is_symlink(), f'Repository symlink: {name}'
assert not (root / 'scripts').exists() and not (root / 'data').exists()
assert {p.name for p in (root / 'setup').iterdir()} == {'git', 'README.md'}
assert not list((root / 'os').glob('*/setup/**/*-linux.sh'))
assert not list((root / 'os').glob('*/setup/**/*-debian.sh'))
assert not (root / 'bin').exists()
assert not list((root / 'os').glob('*/bin/install-*'))
assert not list((root / 'os').glob('*/bin/setup-*'))
for path in (root / 'os').rglob('*'):
    if path.is_file() and ('bin' in path.parts or path.suffix in {'.sh', '.py'}):
        if path.read_bytes().startswith(b'#!'):
            assert os.access(path, os.X_OK), f'Entrypoint is not executable: {path}'

if sys.platform == 'linux':
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory).resolve()
        desktop = work / 'os/linux/setup/desktop'
        desktop.mkdir(parents=True)
        shutil.copytree(root / 'lib', work / 'lib')
        commands = work / 'bin'
        commands.mkdir()
        for new in ['os/linux/setup/desktop/install-fonts.sh', 'os/linux/setup/desktop/setup-gnome.sh']:
            shutil.copyfile(root / new, work / new)
            (work / new).chmod(0o755)
        font = desktop / 'install-nerd-font.sh'
        font.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$FONT_CALLS"\n')
        font.chmod(0o755)
        for name in ['gsettings', 'curl', 'unzip', 'fc-cache']:
            command = commands / name
            command.write_text('#!/bin/sh\nexit 0\n')
            command.chmod(0o755)
        log = work / 'fonts'
        env = dict(os.environ, HOME=str(work), PATH=f'{commands}:{os.environ["PATH"]}', FONT_CALLS=str(log))
        for entry, expected in [('os/linux/setup/desktop/install-fonts.sh', ['JetBrainsMono', 'NerdFontsSymbolsOnly', 'FiraCode', 'Hack']),
                              ('os/linux/setup/desktop/setup-gnome.sh', ['FiraCode'])]:
            log.write_text('')
            result = subprocess.run([str(work / entry)], cwd=work, env=env,
                                    capture_output=True, text=True, timeout=5)
            assert result.returncode == 0, (entry, result.stderr)
            assert log.read_text().splitlines() == expected, entry
else:
    print('SKIP: execution of Linux-only font/GNOME setup')
print('PASS: canonical layout without repository symlinks; sibling calls use disposable mocks')
