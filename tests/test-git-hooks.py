#!/usr/bin/env python3
"""Check staged-path policy and installation in disposable repositories."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as directory:
    repo = Path(directory).resolve()
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1')
    def git(*args):
        return subprocess.check_output(['git', '-c', 'commit.gpgsign=false', *args], cwd=repo, env=env)
    git('init', '-q')
    git('config', 'user.name', 'Test')
    git('config', 'user.email', 'test@example.invalid')
    shutil.copytree(root / 'setup/git', repo / 'setup/git')
    shutil.copytree(root / 'lib', repo / 'lib')
    def install():
        return subprocess.run(['bash', str(repo / 'setup/git/setup-hooks.sh')], cwd=repo,
                              env=env, capture_output=True, text=True, timeout=5)
    assert install().returncode == install().returncode == 0
    assert git('config', '--local', 'core.hooksPath').strip() == b'setup/git'
    git('config', '--local', 'core.hooksPath', 'custom-hooks')
    assert install().returncode != 0
    assert git('config', '--local', 'core.hooksPath').strip() == b'custom-hooks'
    git('config', '--local', '--unset', 'core.hooksPath')
    assert install().returncode == 0
    def check(expected):
        result = subprocess.run([str(repo / 'setup/git/pre-commit')], cwd=repo, env=env,
                                capture_output=True, text=True, timeout=5)
        assert result.returncode == expected, result.stderr
    target = repo / 'os/unixlike/bin/example'
    target.parent.mkdir(parents=True)
    target.write_text('echo /home/example/private\n')
    git('add', '.')
    check(1)  # No HEAD yet.
    target.write_text('echo "$HOME/private"\n')
    git('add', '.')
    check(0)
    target.write_text('echo /Users/example/private\n')
    check(0)  # Unstaged content must not change the result.
    git('add', '.')
    target.write_text('echo "$HOME/private"\n')
    check(1)  # Nor may an unstaged repair hide a staged violation.
    # Seed a historical path to check relocation without grandfathering new copies.
    git('-c', 'core.hooksPath=/dev/null', 'commit', '-qm', 'fixture')
    git('restore', '.')
    git('mv', 'os/unixlike/bin/example', 'os/unixlike/bin/renamed')
    check(0)
    moved = target.with_name('renamed')
    moved.write_text(moved.read_text() * 2)
    git('add', '.')
    check(1)
    git('reset', '--hard', '-q', 'HEAD')
    snapshot = repo / 'dotfiles/agents/test/settings'
    snapshot.parent.mkdir(parents=True)
    snapshot.write_text('/home/example/snapshot\n')
    git('add', '.')
    check(0)
print('PASS: hook installation, custom hook preservation, staged content, renames and snapshots')
