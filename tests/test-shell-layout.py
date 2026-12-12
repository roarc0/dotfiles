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
    for name in ['unixlike', 'linux', 'macosx', 'gentoo', 'ubuntu', 'archlinux']:
        target = fixture / 'os' / name
        (target / 'bin').mkdir(parents=True)
        source = root / 'os' / name / 'profile'
        text = source.read_text() if source.exists() else ''
        (target / 'profile').write_text(text + f'\nPROFILE_TRACE="${{PROFILE_TRACE:+$PROFILE_TRACE }}{name}"\n')
        command = target / 'bin/profile-precedence'
        command.write_text(f'#!/bin/sh\necho {name}\n')
        command.chmod(0o755)
    (fixture / '.env').write_text('export GOPRIVATE=example.invalid/local/*\n')
    script = r'''
OSTYPE=$TEST_OSTYPE
. "$HOME/env/dotfiles/profile"
command -v install_link >/dev/null || exit 1
command -v link_quadlet >/dev/null && exit 2
printf '%s\n' "$ENV_OS" "$ENV_DISTRO" "$OS_PROFILE" "$OS_PROFILE_EXTRA" "$ENV_PROFILES" "$PROFILE_TRACE"
command -v profile-precedence
for layer in $(printf '%s\n' "$ENV_PROFILES"); do
    case ":$PATH:" in *":$ENV_HOME/os/$layer/bin:"*) ;; *) exit 12 ;; esac
done
[ "$GOPRIVATE" = 'example.invalid/local/*' ] || exit 9
if [ "$ENV_OS" = macos ]; then
    [ "$BROWSER" = open ] || exit 3
    [ -z "${OLLAMA_VULKAN:-}" ] || exit 10
    command -v is_distro >/dev/null && exit 7
    case "$PATH" in *"$ENV_HOME/os/linux/bin"*) exit 4 ;; esac
fi
if [ "$ENV_OS" = linux ]; then
    command -v is_distro >/dev/null || exit 8
    [ "$OLLAMA_VULKAN" = 1 ] || exit 11
fi
if [ "$ENV_DISTRO" = arch ]; then
    case "$PATH" in *"$ENV_HOME/os/archlinux/bin"*) ;; *) exit 5 ;; esac
    case "$(alias usys)" in *aurman*) ;; *) exit 6 ;; esac
fi
'''
    shells = [['sh'], ['bash', '--noprofile', '--norc'], ['bash', '--posix'], ['zsh', '-f']]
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
            profile_os = 'macosx' if expected_os == 'macos' else expected_os
            assert lines[2] == str(fixture / 'os' / profile_os / 'profile'), lines
            extra = fixture / 'os' / ('archlinux' if distro == 'arch' else distro) / 'profile'
            expected_extra = str(extra) if expected_os == 'linux' and extra.parent.is_dir() else ''
            assert lines[3] == expected_extra, lines
            layers = ['unixlike', profile_os]
            if expected_extra: layers.append('archlinux' if distro == 'arch' else distro)
            assert lines[4] == lines[5] == ' '.join(layers), lines
            assert lines[6] == str(fixture / 'os' / layers[-1] / 'bin/profile-precedence'), lines

    for ostype in ['linux-gnu', 'darwin']:
        env = dict(os.environ, HOME=str(test_home), USER='test', NO_COLOR='1')
        result = subprocess.run(['bash','--noprofile','--norc','-c',
                                 'OSTYPE=$1; . "$2" --dry-run', 'bash',ostype,str(root / 'install.sh')],
                                env=env, capture_output=True,text=True,timeout=10)
        assert result.returncode == 0 and 'Setup complete' in result.stdout, result.stderr
        assert not (test_home / '.profile').exists(), 'Dry run created user links'

print('PASS: sh/Bash/Zsh library loading, simulated macOS/Linux selection and installer dry-runs')
