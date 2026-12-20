#!/usr/bin/env python3
"""Exercise the manager on disposable Quadlets, never live services."""
import fcntl
import json
import os
from pathlib import Path
import pty
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
mock = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
name, args = Path(sys.argv[0]).name, sys.argv[1:]
with open(os.environ['APP_CALLS'], 'a') as log:
    log.write(json.dumps([name, *args]) + '\n')
if name == 'podman':
    if args[0] == 'auto-update':
        assert '--dry-run' in args, 'Status must never apply updates'
        if os.environ.get('FAIL_REGISTRY'): sys.exit(18)
        print('dashboard pending\nsonarr false')
        sys.exit(0)
    sys.exit(17 if os.environ.get('FAIL_PULL') else 0)
if name == 'ss':
    if os.environ.get('ACTIVE'):
        print('tcp LISTEN 0 128 127.0.0.1:8080 0.0.0.0:* cgroup:/fixture/dashboard.service/runtime')
        print('tcp LISTEN 0 128 127.0.0.1:8989 0.0.0.0:* cgroup:/fixture/sonarr.service/runtime')
        if os.environ.get('MANY_PORTS'):
            for port in range(9000, 9010):
                print(f'udp UNCONN 0 0 127.0.0.1:{port} 0.0.0.0:* cgroup:/fixture/dashboard.service/runtime')
    print('tcp LISTEN 0 128 *:8384 *:* cgroup:/fixture/syncthing.service')
    print('tcp LISTEN 0 128 *:9999 *:* cgroup:/fixture/syncthing.service-other')
    if os.environ.get('DIRECT_URLS'):
        for app, port in [('homeassistant', 8123), ('jellyfin', 8096), ('mldonkey', 4081),
                          ('portainer', 9443), ('prowlarr', 9696), ('radarr', 7878), ('transmission', 9091)]:
            address = '127.0.0.1' if app == 'mldonkey' else '0.0.0.0'
            print(f'tcp LISTEN 0 128 {address}:{port} 0.0.0.0:* cgroup:/fixture/{app}.service')
    sys.exit(0)
if name == 'tailscale':
    if args == ['status', '--json']:
        print(json.dumps({'BackendState': 'Stopped' if os.environ.get('OFFLINE') else 'Running',
                          'Self': {'DNSName': 'test.example.ts.net.'}}))
        sys.exit(0)
    if args[:3] == ['serve', 'status', '--json']:
        print(os.environ.get('SERVE_CONFIG') or json.dumps({'TCP': {'443': {'HTTPS': True}},
              'Web': {'test.example.ts.net:443': {'Handlers': {'/': {'Proxy': 'http://127.0.0.1:8080'}}}}}))
        sys.exit(0)
    sys.exit('Unexpected Tailscale command')
if name == 'sudo':
    sys.exit(0)
action = args[1]
app = args[2].removesuffix('.service') if len(args) > 2 else ''
units = Path.home() / '.config/containers/systemd'
native = Path.home() / 'native-enabled'
if action == 'show':
    if (units / (app + '.container')).exists():
        print('FragmentPath=/run/user/1000/systemd/generator/' + app + '.service')
        state = os.environ.get('APP_STATE', 'active' if os.environ.get('ACTIVE') else 'inactive')
        print('UnitFileState=generated\nActiveState=' + state)
        print('ControlGroup=/fixture/' + app + '.service')
    elif app == 'syncthing':
        print('FragmentPath=/usr/lib/systemd/user/syncthing.service')
        print('UnitFileState=' + ('enabled' if native.exists() else 'disabled'))
        print('ActiveState=' + ('active' if native.exists() else 'inactive'))
        print('ControlGroup=/fixture/syncthing.service')
    else:
        print('FragmentPath=\nUnitFileState=\nActiveState=inactive')
elif os.environ.get('FAIL_ACTION') == action:
    sys.exit(19)
elif action in ('enable', 'disable'):
    if action == 'enable': native.touch()
    else: native.unlink(missing_ok=True)
'''

with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    repo, home, commands = work / 'repo with spaces', work / 'home', work / 'bin'
    apps = repo / 'apps'
    apps.mkdir(parents=True)
    commands.mkdir()
    units = home / '.config/containers/systemd'
    units.mkdir(parents=True)
    shutil.copytree(root / 'lib', repo / 'lib')
    shutil.copy2(root / 'apps/apps.sh', apps / 'apps.sh')
    for source in sorted((root / 'apps').glob('*/*.container')):
        app = source.parent.name
        (apps / app).mkdir()
        for suffix in ('run.sh', f'{app}.container'):
            shutil.copy2(root / 'apps' / app / suffix, apps / app / suffix)
    shutil.copy2(root / 'apps/media.network', apps / 'media.network')
    (home / 'native-enabled').touch()
    data = apps / 'dashboard/data'
    data.mkdir()
    (data / 'keep').write_text('app data')
    for name in ('systemctl', 'podman', 'ss', 'tailscale', 'sudo'):
        command = commands / name
        command.write_text(mock)
        command.chmod(0o755)
    log = work / 'calls'
    env = dict(os.environ, HOME=str(home), PATH=f'{commands}:{os.environ["PATH"]}', APP_CALLS=str(log))

    def run(*args, expected=0, **extra):
        log.write_text('')
        result = subprocess.run([str(apps / 'apps.sh'), *args], env=dict(env, **extra),
                                capture_output=True, text=True, timeout=10)
        assert result.returncode == expected, (args, result)
        calls = [json.loads(line) for line in log.read_text().splitlines()]
        return result, [c for c in calls if c[:3] != ['systemctl', '--user', 'show']
                        and c[:2] != ['podman', 'auto-update'] and c[0] not in ('ss', 'tailscale')]

    def status():
        return {parts[0]: parts[1:] for line in (apps / 'apps.status').read_text().splitlines()
                if not line.startswith('#') and (parts := line.split())}

    result, calls = run('status')
    assert not calls and status()['dashboard'][:4] == ['quadlet', 'no', 'inactive', '-']
    assert status()['syncthing'][:3] == ['native', 'yes', 'active']
    assert status()['syncthing'][4:6] == ['OS-package', '*:8384/tcp']
    assert status()['syncthing'][6] == 'http://test.example.ts.net:8384/'
    assert status()['dashboard'][6] == '-', 'Stopped apps must not advertise a live URL'
    _, calls = run('enable', 'dashboard', '../sonarr', expected=2)
    assert not calls, 'Validate every name before making any change'
    lock = os.open(apps, os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run('status', expected=1)
    finally:
        os.close(lock)

    _, calls = run('enable', 'dashboard')
    assert (units / 'dashboard.container').resolve() == apps / 'dashboard/dashboard.container'
    assert calls[-1] == ['systemctl', '--user', 'restart', 'dashboard']
    _, calls = run('enable', 'dashboard')
    assert calls == [['systemctl', '--user', 'start', 'dashboard.service']]
    _, calls = run('restart')
    assert calls == [['systemctl', '--user', 'restart', 'dashboard.service'],
                     ['systemctl', '--user', 'restart', 'syncthing.service']]
    result, calls = run('update')
    assert [c for c in calls if c[0] == 'podman'] == [['podman', 'pull', 'docker.io/library/nginx:alpine']]
    assert 'OS package manager (skipped)' in result.stdout
    timestamp = status()['dashboard'][3]
    assert timestamp.endswith('Z') and status()['syncthing'][3] == '-'
    result, calls = run('status', ACTIVE='1')
    assert not calls and status()['dashboard'][4:] == [
        'available', '127.0.0.1:8080/tcp', 'https://test.example.ts.net:443/']
    assert '\x1b[' not in result.stdout, 'Piped output must be plain text'
    for no_color, terminal in [(False, 'xterm-256color'), (True, 'xterm-256color'), (False, 'dumb')]:
        terminal_env = dict(env, TERM=terminal, APP_STATE='failed')
        terminal_env.pop('NO_COLOR', None)
        if no_color:
            terminal_env['NO_COLOR'] = ''
        master, slave = pty.openpty()
        try:
            result = subprocess.run([str(apps / 'apps.sh'), 'status', 'dashboard', 'syncthing'],
                                    env=terminal_env, stdout=slave, stderr=subprocess.PIPE, timeout=10)
            assert result.returncode == 0, result.stderr
            output = os.read(master, 16384).decode()
            colored = not no_color and terminal != 'dumb'
            assert ('\x1b[' in output) == colored, output
            if colored:
                assert '\x1b[31;01mfailed' in output
                assert '\x1b[32;01mactive' in output
                assert '\x1b[33;01mnot-running' in output
            assert '\x1b[' not in (apps / 'apps.status').read_text()
        finally:
            os.close(master)
            os.close(slave)
    assert status()['sonarr'][4] == 'not-running', 'Do not claim stopped apps are current'
    result, calls = run('status', ACTIVE='1', MANY_PORTS='1')
    assert '127.0.0.1:9009/udp' in result.stdout
    assert all(len(line) <= 105 for line in result.stdout.splitlines() if line.startswith('  '))
    result, calls = run('status', ACTIVE='1', FAIL_REGISTRY='1')
    assert not calls and status()['dashboard'][4] == 'unknown'
    assert 'failed/timed out' in result.stderr
    _, calls = run('update', 'dashboard', expected=1, FAIL_PULL='1')
    assert len(calls) == 1 and status()['dashboard'][3] == timestamp
    run('disable', 'dashboard', expected=1, FAIL_ACTION='stop')
    assert (units / 'dashboard.container').is_symlink()
    _, calls = run('disable', 'dashboard')
    assert calls == [['systemctl', '--user', 'stop', 'dashboard.service'],
                     ['systemctl', '--user', 'daemon-reload']]
    assert not (units / 'dashboard.container').exists() and (data / 'keep').read_text() == 'app data'
    assert status()['dashboard'][0:2] == ['quadlet', 'no']
    run('enable', 'dashboard')
    run('disable', 'syncthing')
    assert status()['syncthing'][0:2] == ['native', 'no']
    run('enable', 'syncthing')
    assert not (units / 'syncthing.container').exists(), 'Do not replace native services with containers'

    # A failed app must not prevent a later enabled app from updating.
    (units / 'dashboard.container').unlink()
    (units / 'dashboard.container').write_text('unrelated config')
    (units / 'sonarr.container').symlink_to(apps / 'sonarr/sonarr.container')
    _, calls = run('update', expected=1)
    assert (units / 'dashboard.container').read_text() == 'unrelated config'
    assert status()['sonarr'][3].endswith('Z')
    assert (home / 'downloads/torrents/tv').is_dir()
    assert (units / 'media.network').is_symlink()
    run('status', ACTIVE='1')
    assert status()['sonarr'][4] == 'current'
    _, calls = run('disable', 'dashboard', expected=1)
    assert not calls and (units / 'dashboard.container').read_text() == 'unrelated config'
    _, calls = run('update', 'sonarr', expected=1, FAIL_ACTION='restart')
    assert calls[-1] == ['systemctl', '--user', 'restart', 'sonarr']
    run('disable', 'sonarr')
    assert (units / 'media.network').is_symlink(), 'Shared network must survive disabling an app'

    for app in ('homeassistant', 'jellyfin', 'mldonkey', 'portainer', 'prowlarr', 'radarr', 'transmission'):
        (units / f'{app}.container').symlink_to(apps / app / f'{app}.container')
    run('status', ACTIVE='1', DIRECT_URLS='1')
    for app, port in [('homeassistant', 8123), ('jellyfin', 8096), ('prowlarr', 9696), ('radarr', 7878)]:
        assert status()[app][6] == f'http://test.example.ts.net:{port}/'
    assert status()['transmission'][6] == 'http://test.example.ts.net:9091/transmission/web/'
    assert status()['portainer'][6] == 'https://test.example.ts.net:9443/'
    assert status()['mldonkey'][6] == 'http://127.0.0.1:4081/', 'Loopback listeners must stay local without Serve'
    run('status', ACTIVE='1', DIRECT_URLS='1', OFFLINE='1')
    assert status()['jellyfin'][6] == 'http://127.0.0.1:8096/'
    assert status()['syncthing'][6] == 'http://127.0.0.1:8384/'

    # serve: running loopback apps get HTTPS; other targets on a port are never replaced.
    (units / 'dashboard.container').unlink()
    for app in ('dashboard', 'sonarr'):
        (units / f'{app}.container').symlink_to(apps / app / f'{app}.container')

    def sudo_calls(calls):
        return [c for c in calls if c[0] == 'sudo']
    log.write_text('')
    run('serve', 'dashboard', 'sonarr', 'jellyfin', ACTIVE='1')
    calls = [json.loads(line) for line in log.read_text().splitlines()]
    assert sudo_calls(calls) == [
        ['sudo', 'tailscale', 'serve', '--bg', '--yes', '--https=443', 'http://127.0.0.1:8080'],
        ['sudo', 'tailscale', 'serve', '--bg', '--yes', '--https=8989', 'http://127.0.0.1:8989']], calls
    for config in [{'Web': {'test.example.ts.net:443': {'Handlers': {'/': {'Proxy': 'http://127.0.0.1:8123'}}}}},
                   {'TCP': {'443': {'TCPForward': '127.0.0.1:8443'}}}]:
        log.write_text('')
        run('serve', 'dashboard', expected=1, ACTIVE='1', SERVE_CONFIG=json.dumps(config))
        calls = [json.loads(line) for line in log.read_text().splitlines()]
        assert not sudo_calls(calls), 'Conflicting Serve config must stop before sudo'
    log.write_text('')
    run('serve', 'dashboard')
    assert not sudo_calls([json.loads(line) for line in log.read_text().splitlines()]), 'Stopped apps are not served'

print('PASS: inventory, bulk selection, timestamps, locking, native services, failure isolation and data preservation, Tailscale HTTPS serving')
