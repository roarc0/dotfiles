#!/usr/bin/env python3
"""Check shared-library loading and OS selection in isolated shell environments."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='env-layout-') as directory:
    work = Path(directory).resolve()
    test_home = work / 'home'
    fixture = test_home / 'env'
    (fixture / 'dotfiles').mkdir(parents=True)
    shutil.copytree(root / 'dotfiles/shell', fixture / 'dotfiles/shell', symlinks=True)
    shutil.copytree(root / 'lib', fixture / 'lib')
    release = work / 'os-release'
    profile = (root / 'dotfiles/profile').read_text().replace('/etc/os-release', str(release))
    (fixture / 'dotfiles/profile').write_text(profile)
    for name in ['linux', 'macos', 'gentoo', 'ubuntu', 'archlinux']:
        target = fixture / 'os' / name
        (target / 'bin').mkdir(parents=True)
        source = root / 'os' / name / 'profile'
        if source.exists(): shutil.copyfile(source, target / 'profile')
    script = r'''
OSTYPE=$TEST_OSTYPE
. "$HOME/env/dotfiles/profile"
command -v install_link >/dev/null || exit 1
command -v link_quadlet >/dev/null && exit 2
printf '%s\n' "$ENV_OS" "$ENV_DISTRO" "$OS_PROFILE" "$OS_PROFILE_EXTRA"
if [ "$ENV_OS" = macos ]; then
    [ "$BROWSER" = open ] || exit 3
    case "$PATH" in *"$ENV_HOME/os/linux/bin"*) exit 4 ;; esac
fi
if [ "$ENV_DISTRO" = arch ]; then
    case "$PATH" in *"$ENV_HOME/os/archlinux/bin"*) ;; *) exit 5 ;; esac
    case "$(alias usys)" in *aurman*) ;; *) exit 6 ;; esac
fi
'''
    shells = [['bash', '--noprofile', '--norc'], ['bash', '--posix'], ['zsh', '-f']]
    for shell in shells:
        if not shutil.which(shell[0]):
            print(f'SKIP: {shell[0]} profile checks (shell not installed)')
            continue
        for ostype, distro in [('darwin', 'macos'), ('linux-gnu', 'gentoo'),
                              ('linux-gnu', 'ubuntu'), ('linux-gnu', 'arch'), ('linux-gnu', 'unknown')]:
            release.write_text(f'ID={distro}\n')
            env = {'HOME':str(test_home), 'PATH':'/usr/bin:/bin', 'USER':'test',
                   'TERM':'dumb', 'TEST_OSTYPE':ostype, 'ENV_HOME':str(fixture)}
            result = subprocess.run([*shell, '-c', script], env=env, capture_output=True, text=True, timeout=5)
            assert result.returncode == 0, (shell, distro, result.stderr)
            lines = result.stdout.splitlines()
            expected_os = 'macos' if ostype == 'darwin' else 'linux'
            assert lines[:2] == [expected_os, distro], (shell, distro, lines)
            assert lines[2] == str(fixture / 'os' / expected_os / 'profile'), lines
            extra = fixture / 'os' / ('archlinux' if distro == 'arch' else distro) / 'profile'
            expected_extra = str(extra) if expected_os == 'linux' and extra.parent.is_dir() else ''
            assert lines[3] == expected_extra, lines

    for ostype in ['linux-gnu', 'darwin']:
        env = dict(os.environ, HOME=str(test_home), USER='test', NO_COLOR='1')
        result = subprocess.run(['bash','--noprofile','--norc','-c',
                                 'OSTYPE=$1; . "$2" --dry-run', 'bash',ostype,str(root / 'install.sh')],
                                env=env, capture_output=True,text=True,timeout=10)
        assert result.returncode == 0 and 'Setup complete' in result.stdout, result.stderr
        assert not (test_home / '.profile').exists(), 'Dry run created user links'

aliases = {
    'apps/lib.sh':'lib/apps.sh', 'dotfiles/shell/functions.sh':'lib/shell.sh',
    'bin/color_pick':'bin/color-pick', 'bin/screenshot_sel':'bin/screenshot-region',
    'bin/screenrec_sel':'bin/screenrec-region', 'bin/chroot.sh':'bin/enter-chroot',
    'bin/colors.sh':'bin/terminal-colors', 'os/gentoo/bin/chroot.sh':'bin/enter-chroot',
    'setup/gnome-setup.sh':'setup/desktop/setup-gnome-text.sh', 'setup/setup-systemd.sh':'setup/system/setup-tmpfs.sh',
}
for old, new in aliases.items():
    assert (root / old).is_symlink() and (root / old).resolve() == root / new, old
print('PASS: Bash/Zsh library loading, simulated macOS/Linux selection, installer dry-runs, and compatibility links')
