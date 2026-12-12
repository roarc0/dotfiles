#!/usr/bin/env python3
"""Exercise repository helper calls without profile directories on PATH."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

root = Path(__file__).resolve().parents[1]
mock = f'#!{sys.executable}\n' + r'''
import json, os, subprocess, sys
from pathlib import Path
name, args = Path(sys.argv[0]).name, sys.argv[1:]
with open(os.environ['CALL_LOG'], 'a') as log:
    log.write(json.dumps([name, *args]) + '\n')
if name == 'sudo':
    sys.exit(subprocess.call(args))
elif name == 'github-latest':
    print('https://example.invalid/release.tar.gz')
    sys.exit(int(os.environ.get('HELPER_STATUS', '0')))
elif name == 'curl':
    if '-o' in args:
        Path(args[args.index('-o') + 1]).touch()
elif name == 'tar':
    dest = Path(args[args.index('-C') + 1])
    for binary in ['fzf', 'golangci-lint']:
        target = dest / binary
        target.write_text(Path(__file__).read_text())
        target.chmod(0o755)
elif name == 'inotify-exec':
    sys.exit(subprocess.call(args[1:]))
elif name == 'wget':
    assert 'https://api.telegram.org/botfixture-token/sendMessage' in args
    assert any('chat_id=fixture-chat&' in arg for arg in args)
'''

with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    repo, home, commands = work / 'repo with spaces', work / 'home', work / 'commands'
    home.mkdir()
    commands.mkdir()
    callers = [
        'os/ubuntu/bin/usys',
        'os/linux/bin/pam-notify',
        'os/unixlike/bin/tg-notify',
        'os/unixlike/bin/plantuml-live',
        'os/unixlike/setup/tools/install-fzf.sh',
        'os/unixlike/setup/tools/install-golangci-lint.sh',
        'dotfiles/config/waybar/modules/net-speed.sh',
        'lib/shell.sh',
    ]
    for name in callers:
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / name, target)
    for name in [
        'os/ubuntu/bin/snap-clean', 'os/linux/bin/flatpak-update',
        'os/unixlike/bin/github-latest', 'os/linux/bin/inotify-exec',
        'os/unixlike/bin/plantuml', 'os/linux/bin/net-speed',
    ]:
        target = repo / name
        target.write_text(mock)
        target.chmod(0o755)
    for name in ['sudo', 'apt', 'snap', 'do-release-upgrade', 'curl', 'tar', 'wget']:
        target = commands / name
        target.write_text(mock)
        target.chmod(0o755)
    log = work / 'calls'
    env = dict(os.environ, HOME=str(home), PATH=f'{commands}:/usr/bin:/bin',
               CALL_LOG=str(log), PAM_SERVICE='login', PAM_TYPE='auth',
               PAM_USER='test', PAM_TTY='tty1')
    env.pop('ENV_HOME', None)
    env.pop('HELPER_STATUS', None)
    assert shutil.which('flatpak-update', path=env['PATH']) is None
    assert shutil.which('github-latest', path=env['PATH']) is None

    def run(name, *args, status=(0,), **extra):
        log.write_text('')
        result = subprocess.run([str(repo / name), *args], cwd=work,
                                env=dict(env, **extra), capture_output=True,
                                text=True, timeout=5)
        assert result.returncode in status, (name, result)
        assert 'not found' not in result.stderr, (name, result.stderr)
        return [json.loads(line) for line in log.read_text().splitlines()]

    calls = run('os/ubuntu/bin/usys')
    assert calls[-3:] == [['snap-clean'], ['flatpak-update'], ['do-release-upgrade', '-pc']], calls

    (repo / '.env').write_text('TELEGRAM_TOKEN=fixture-token\nTELEGRAM_CHATID=fixture-chat\n')
    calls = run('os/linux/bin/pam-notify')
    # tg-notify intentionally launches wget in the background.
    deadline = time.monotonic() + 5
    while not calls and time.monotonic() < deadline:
        time.sleep(0.01)
        calls = [json.loads(line) for line in log.read_text().splitlines()]
    assert len(calls) == 1 and calls[0][0] == 'wget', calls
    assert any('text=login failed: login auth test tty1' in arg for arg in calls[0]), calls
    (repo / '.env').unlink()
    run('os/unixlike/bin/tg-notify', 'test', status=(1, 2))
    assert not log.read_text(), 'Missing settings must not send a notification'

    calls = run('os/unixlike/bin/plantuml-live', 'diagram.puml')
    assert calls == [['inotify-exec', 'diagram.puml', 'plantuml', 'diagram.puml'],
                     ['plantuml', 'diagram.puml']], calls
    assert run('dotfiles/config/waybar/modules/net-speed.sh') == [['net-speed', 'wlan0']]

    for binary, project in [('fzf', 'junegunn/fzf'), ('golangci-lint', 'golangci/golangci-lint')]:
        script = f'os/unixlike/setup/tools/install-{binary}.sh'
        calls = run(script)
        assert calls[0] == ['github-latest', project], calls
        assert calls[-1] == [binary, '--version'], calls
        assert (home / '.local/bin' / binary).is_file()
        calls = run(script, status=(1,), HELPER_STATUS='23')
        assert calls == [['github-latest', project]], calls

print('PASS: updater, installers, notifications, PlantUML and Waybar find helpers without profile PATH; no downloads or messages sent')
