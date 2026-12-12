#!/usr/bin/env python3
"""Install and repair configs in isolated Linux/macOS homes with host actions mocked."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory).resolve()
    repo = work / 'env'
    shutil.copytree(root / 'lib', repo / 'lib')
    shutil.copyfile(root / 'install.sh', repo / 'install.sh')
    (repo / 'dotfiles/config').mkdir(parents=True)
    for name in ['zshrc', 'zshenv', 'p10k.zsh', 'bashrc', 'gitconfig', 'profile']:
        (repo / 'dotfiles' / name).write_text('fixture\n')
    for name in ['user-dirs.dirs', 'user-dirs.locale', 'Code/User/settings.json',
                 'bat/config', 'kitty/kitty.conf', 'sway/config', 'gtk-4.0/settings.ini']:
        target = repo / 'dotfiles/config' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('fixture\n')
    for name in ['icons', 'fonts']:
        (repo / 'dotfiles/local/share' / name).mkdir(parents=True)
    (repo / 'os/unixlike/setup/shell').mkdir(parents=True)
    (repo / 'os/linux/setup/desktop').mkdir(parents=True)
    (repo / 'os/unixlike/setup/shell/setup-oh-my-zsh.sh').write_text('true\n')
    icons = repo / 'os/linux/setup/desktop/setup-folder-icons.py'
    icons.write_text('#!/bin/sh\necho called >> "$HOME/icons-called"\n')
    icons.chmod(0o755)
    (repo / 'os/unixlike/bin').mkdir(parents=True)
    defaults = repo / 'os/macosx/setup/setup-defaults.sh'
    defaults.parent.mkdir(parents=True, exist_ok=True)
    defaults.write_text('#!/bin/sh\nexit 88\n')
    defaults.chmod(0o755)
    mock = work / 'mock'
    mock.mkdir()
    for name in ['chattr']:
        command = mock / name
        command.write_text('#!/bin/sh\nexit 0\n')
        command.chmod(0o755)
    for ostype in ['linux-gnu', 'darwin']:
        home = work / ostype
        home.mkdir()
        env = dict(os.environ, HOME=str(home), USER='test', ENV_HOME=str(repo), NO_COLOR='1',
                   PATH=f'{mock}:{os.environ["PATH"]}')
        def run(script, *args):
            return subprocess.run(['bash', '--noprofile', '--norc', '-c',
                                   'OSTYPE=$1; entry=$2; shift 2; . "$entry" "$@"', 'bash', ostype, str(script), *args],
                                  env=env, input='n\n', text=True, capture_output=True, timeout=10)

        for _ in range(2):
            result = run(repo / 'install.sh')
            assert result.returncode == 0 and 'Setup complete' in result.stdout, result
            assert (home / '.profile').resolve() == repo / 'dotfiles/profile'
            assert (home / '.config/bat').resolve() == repo / 'dotfiles/config/bat'
            assert (home / '.config/kitty').resolve() == repo / 'dotfiles/config/kitty'
        if ostype == 'darwin':
            assert (home / 'Library/Application Support/Code').resolve() == repo / 'dotfiles/config/Code'
            assert not (home / 'Library/Application Support/bat').exists()
            assert not (home / '.config/sway').exists()
            assert not (home / 'Library/Application Support/sway').exists()
        else:
            assert (home / 'icons-called').read_text() == 'called\ncalled\n'
            assert (home / '.config/sway').is_symlink()
            assert (home / '.config/user-dirs.dirs').is_symlink()

        legacy = home / '.config/vscode'
        legacy.symlink_to(repo / 'dotfiles/config/vscode')
        assert run(repo / 'install.sh').returncode == 0
        assert legacy.resolve() == repo / 'dotfiles/config/Code/User'
        assert (legacy / 'settings.json').read_text() == 'fixture\n'
        original, = home.glob('.config/vscode.before-env.*/original')
        assert original.is_symlink() and original.readlink() == repo / 'dotfiles/config/vscode'

        target = home / '.bashrc'
        target.unlink()
        target.write_text('local customization')
        (home / '.bashrc.bak').write_text('older backup')
        result = run(root / 'os/unixlike/bin/dotfiles-doctor', '--fix')
        assert result.returncode == 0, result.stderr
        assert target.resolve() == repo / 'dotfiles/bashrc'
        backup, = home.glob('.bashrc.before-env.*/original')
        assert backup.read_text() == 'local customization'
        assert (home / '.bashrc.bak').read_text() == 'older backup'
        assert run(root / 'os/unixlike/bin/dotfiles-doctor', '--fix').returncode == 0
        assert len(list(home.glob('.bashrc.before-env.*'))) == 1
        result = run(repo / 'install.sh', '--uninstall')
        assert result.returncode == 0, result.stderr
        assert not target.is_symlink() and backup.read_text() == 'local customization'
        assert not (home / '.config/bat').is_symlink()
        assert not (home / 'Library/Application Support/Code').is_symlink()

print('PASS: fresh/repeated Linux/macOS installs, platform destinations, declined defaults, doctor backups and uninstall')
