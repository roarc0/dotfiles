#!/usr/bin/env python3
"""Exercise the consolidated snapshot paths without touching real agent/package state."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory).resolve()
    home, repo, commands = work / 'home', work / 'repo', work / 'commands'
    home.mkdir()
    commands.mkdir()
    for name, body in {
        'hostname': '#!/bin/sh\necho testhost\n',
        'brew': '#!/bin/sh\n[ "$*" = leaves ] || exit 99\necho example\n',
    }.items():
        command = commands / name
        command.write_text(body)
        command.chmod(0o755)
    env = dict(os.environ, HOME=str(home), ENV_HOME=str(repo), PATH=f'{commands}:{os.environ["PATH"]}')
    def run(script, action):
        result = subprocess.run([str(root / script), action], cwd=work, env=env,
                                capture_output=True, text=True, timeout=5)
        assert result.returncode == 0, (script, result.stdout, result.stderr)
        return result.stdout

    settings = home / '.claude/settings.json'
    settings.parent.mkdir()
    settings.write_text('{"theme":"dark"}\n')
    run('os/unixlike/bin/agent-backup', 'save')
    saved = repo / 'dotfiles/agents/testhost/claude/settings.json'
    assert saved.read_bytes() == settings.read_bytes()
    assert 'claude/settings.json' in run('os/unixlike/bin/agent-backup', 'list')
    settings.write_text('{}\n')
    run('os/unixlike/bin/agent-backup', 'restore')
    assert saved.read_bytes() == settings.read_bytes()
    packages = repo / 'dotfiles/snapshots/testhost/brew.txt'
    packages.parent.mkdir(parents=True)
    packages.write_text('example\n')
    assert 'no changes since last snapshot' in run('os/unixlike/bin/pkg-snapshot', 'diff')
    assert not (repo / 'data').exists()
print('PASS: save/list/restore agent configs and compare package inventories under dotfiles; disposable home only')
