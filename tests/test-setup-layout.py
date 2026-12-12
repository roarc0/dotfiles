#!/usr/bin/env python3
"""Check relocated entrypoints and exercise sibling calls without installing software."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
# These public paths must keep working after the setup reorganization.
aliases = {'bin/install-alacritty-desktop': 'setup/desktop/install-alacritty-desktop-linux.sh',
 'bin/install-awscli': 'setup/tools/install-awscli-linux.sh',
 'bin/install-bun': 'setup/tools/install-bun.sh',
 'bin/install-circleci': 'setup/tools/install-circleci.sh',
 'bin/install-cloudflared-deb': 'setup/tools/install-cloudflared-debian.sh',
 'bin/install-docker-plugins': 'setup/tools/install-docker-plugins-linux.sh',
 'bin/install-flatpaks': 'setup/desktop/install-flatpaks-linux.sh',
 'bin/install-flux': 'setup/tools/install-flux-linux.sh',
 'bin/install-fonts': 'setup/desktop/install-fonts-linux.sh',
 'bin/install-fzf': 'setup/tools/install-fzf.sh',
 'bin/install-generic-tools': 'setup/tools/install-generic-tools.sh',
 'bin/install-go': 'setup/tools/install-go.sh',
 'bin/install-go-tools': 'setup/tools/install-go-tools.sh',
 'bin/install-golangci-lint': 'setup/tools/install-golangci-lint.sh',
 'bin/install-helm': 'setup/tools/install-helm-linux.sh',
 'bin/install-k8s': 'setup/tools/install-k8s-linux.sh',
 'bin/install-llm-stuff': 'setup/tools/install-llm-tools-linux.sh',
 'bin/install-nerd-font': 'setup/desktop/install-nerd-font-linux.sh',
 'bin/install-rpk': 'setup/tools/install-rpk-linux.sh',
 'bin/install-rust-tools': 'setup/tools/install-rust-tools.sh',
 'bin/install-tmux': 'setup/desktop/setup-tmux.sh',
 'bin/install-ubuntu-tools': 'setup/tools/install-ubuntu-tools.sh',
 'bin/install-zed': 'setup/desktop/install-zed-linux.sh',
 'bin/setup-folder-icons': 'setup/desktop/setup-folder-icons.py',
 'bin/setup-gnome': 'setup/desktop/setup-gnome.sh',
 'setup/check-network.sh': 'setup/system/check-network.sh',
 'setup/setup-duckdns.sh': 'setup/system/setup-duckdns.sh',
 'setup/duckdns.env.example': 'setup/system/duckdns.env.example',
 'setup/setup-media-disk.sh': 'setup/system/setup-media-disk.sh',
 'setup/49-media-disk.rules': 'setup/system/49-media-disk.rules',
 'setup/setup-grub.sh': 'setup/system/setup-grub.sh',
 'setup/setup-tmpfs.sh': 'setup/system/setup-tmpfs.sh',
 'setup/setup-wireshark-debian.sh': 'setup/system/setup-wireshark-debian.sh',
 'setup/setup-npm.sh': 'setup/tools/setup-npm.sh',
 'setup/setup-gnome-text.sh': 'setup/desktop/setup-gnome-text.sh',
 'setup/setup-oh-my-zsh.sh': 'setup/desktop/setup-oh-my-zsh.sh',
 'setup/setup-sway.sh': 'setup/desktop/setup-sway.sh',
 'setup/setup-zim.sh': 'setup/desktop/setup-zim.sh',
 'setup/gnome-setup.sh': 'setup/desktop/setup-gnome-text.sh',
 'setup/setup-systemd.sh': 'setup/system/setup-tmpfs.sh'}

for old, new in aliases.items():
    link, target = root / old, root / new
    assert link.is_symlink() and link.resolve() == target, old
    assert not Path(os.readlink(link)).is_absolute(), old
    assert target.is_file() and not target.is_symlink(), new
for entry in [*(root / 'bin').glob('install-*'), *(root / 'bin').glob('setup-*'),
              *(root / 'setup').glob('*.sh')]:
    assert entry.is_symlink(), f'Setup implementation is outside its category: {entry}'

if sys.platform == 'linux':
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory).resolve()
        desktop = work / 'setup/desktop'
        desktop.mkdir(parents=True)
        commands = work / 'bin'
        commands.mkdir()
        for old in ['bin/install-fonts', 'bin/setup-gnome']:
            new = aliases[old]
            shutil.copyfile(root / new, work / new)
            (work / new).chmod(0o755)
            (work / old).symlink_to(os.readlink(root / old))
        font = desktop / 'install-nerd-font-linux.sh'
        font.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$FONT_CALLS"\n')
        font.chmod(0o755)
        gsettings = commands / 'gsettings'
        gsettings.write_text('#!/bin/sh\nexit 0\n')
        gsettings.chmod(0o755)
        log = work / 'fonts'
        env = dict(os.environ, HOME=str(work), PATH=f'{commands}:{os.environ["PATH"]}', FONT_CALLS=str(log))
        for old, expected in [('bin/install-fonts', ['JetBrainsMono', 'NerdFontsSymbolsOnly', 'FiraCode', 'Hack']),
                              ('bin/setup-gnome', ['FiraCode'])]:
            for entry in [old, aliases[old]]:
                log.write_text('')
                result = subprocess.run([str(work / entry)], cwd=work, env=env,
                                        capture_output=True, text=True, timeout=5)
                assert result.returncode == 0, (entry, result.stderr)
                assert log.read_text().splitlines() == expected, entry
else:
    print('SKIP: execution of Linux-only font/GNOME setup')
print('PASS: setup compatibility links and canonical layout; sibling calls use disposable mocks')
