#!/usr/bin/env python3
"""Exercise every app lifecycle using disposable links and mocked service commands."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
# Jellyfin reads the same media disk as the Arr apps, keeping its container path.
for app, target in [('jellyfin', '/data/media:ro'), ('sonarr', '/media'), ('radarr', '/media')]:
    assert f'Volume=/mnt/data/media:{target}' in (root / f'apps/{app}/{app}.container').read_text()
mock = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
name = Path(sys.argv[0]).name
args = sys.argv[1:]
with open(os.environ['APP_CALLS'], 'a') as log:
    log.write(json.dumps([name, *args]) + '\n')
fail = os.environ.get('APP_FAIL', '')
if name == 'podman' and args[0] == 'pull' and fail == 'pull': sys.exit(17)
if name == 'systemctl' and args[1] == 'daemon-reload' and fail == 'reload': sys.exit(18)
if name == 'systemctl' and args[1] == 'stop' and fail == 'stop': sys.exit(19)
'''
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    for name in ['podman', 'systemctl']:
        command = work / name
        command.write_text(mock)
        command.chmod(0o755)
    test_home = work / 'home'
    units = test_home / '.config/containers/systemd'
    units.mkdir(parents=True)
    log = work / 'calls'
    env = dict(os.environ, HOME=str(test_home), PATH=f'{work}:{os.environ["PATH"]}', APP_CALLS=str(log))
    for entrypoint in sorted((root / 'apps').glob('*/run.sh')):
        name = entrypoint.parent.name
        source = entrypoint.with_name(f'{name}.container')
        image = next(line.removeprefix('Image=') for line in source.read_text().splitlines() if line.startswith('Image='))
        link = units / f'{name}.container'
        network = units / 'media.network'
        for action, failure in [('update', ''), ('update', 'pull'), ('update', 'reload'),
                                ('stop', ''), ('stop', 'stop')]+([('remove', ''), ('remove', 'stop')] if name == 'mldonkey' else []):
            link.unlink(missing_ok=True)
            link.symlink_to(source)
            log.write_text('')
            network.unlink(missing_ok=True)
            result = subprocess.run(['sh', str(entrypoint), action], env=dict(env, APP_FAIL=failure),
                                    capture_output=True, text=True, timeout=5)
            calls = [json.loads(line) for line in log.read_text().splitlines()]
            if action == 'update':
                expected = [['podman', 'pull', image]]
                if failure != 'pull': expected.append(['systemctl', '--user', 'daemon-reload'])
                if not failure: expected.append(['systemctl', '--user', 'restart', name])
                status = {'':0, 'pull':17, 'reload':18}[failure]
                assert link.resolve() == source
                if 'Network=media.network' in source.read_text() and failure != 'pull':
                    assert network.resolve() == root / 'apps/media.network'
            elif action == 'stop' and name in ['dashboard', 'mldonkey']:
                expected = [['systemctl', '--user', 'stop', name]]
                status = 19 if failure else 0
                assert link.is_symlink(), 'Stop-only app was uninstalled'
            else:
                expected = [['systemctl', '--user', 'stop', name], ['systemctl', '--user', 'disable', name],
                            ['systemctl', '--user', 'daemon-reload'], ['podman', 'rm', '-f', name]]
                status = 0
                assert not link.is_symlink(), 'Removal left the Quadlet installed'
            assert calls == expected, (name, action, failure, calls)
            assert result.returncode == status, (name, action, failure, result.stderr)
            if name == 'sonarr' and action == 'update':
                assert (test_home / 'downloads/torrents/tv').is_dir()

    log.write_text('')
    result = subprocess.run(['sh', '-c', 'set -e; . "$1"; install_app', 'sh', str(root / 'lib/apps.sh')],
                            env=dict(env, NAME='dashboard', IMAGE='docker.io/library/nginx:alpine',
                                     APP_DIR=str(root / 'apps/dashboard'), QUADLET_DIR=str(units)),
                            capture_output=True, text=True, timeout=5)
    assert result.returncode == 0, result.stderr
    assert [json.loads(line) for line in log.read_text().splitlines()] == [
        ['podman','pull','docker.io/library/nginx:alpine'], ['systemctl','--user','daemon-reload'],
        ['systemctl','--user','start','dashboard'],
    ]

    # A shared network belongs to all media apps; removal must leave it installed.
    network.unlink(missing_ok=True)
    for action in ['update', 'update', 'stop']:
        result = subprocess.run(['sh', str(root / 'apps/sonarr/run.sh'), action], env=env,
                                capture_output=True, text=True, timeout=5)
        assert result.returncode == 0, result.stderr
        assert network.resolve() == root / 'apps/media.network'
    network.unlink()
    network.write_text('custom network')
    log.write_text('')
    result = subprocess.run(['sh', str(root / 'apps/sonarr/run.sh'), 'update'], env=env,
                            capture_output=True, text=True, timeout=5)
    assert result.returncode != 0 and network.read_text() == 'custom network'
    assert 'systemctl' not in log.read_text(), 'Conflict must stop before reload/restart'

    fixture = work / 'apps/sonarr'
    fixture.mkdir(parents=True)
    (fixture / 'sonarr.container').write_text('[Container]\nNetwork=media.network\n')
    log.write_text('')
    result = subprocess.run(['sh', '-c', 'set -e; . "$1"; link_quadlet', 'sh', str(root / 'lib/apps.sh')],
                            env=dict(env, NAME='sonarr', APP_DIR=str(fixture), QUADLET_DIR=str(work / 'empty-units')),
                            capture_output=True, text=True, timeout=5)
    assert result.returncode != 0 and 'Missing' in result.stderr
    assert not log.read_text(), 'Missing dependency must stop before reload'

    # App links, like shared network links, must not replace unrelated configuration.
    link = units / 'dashboard.container'
    link.unlink()
    link.write_text('custom container')
    log.write_text('')
    result = subprocess.run(['sh', str(root / 'apps/dashboard/run.sh'), 'update'], env=env,
                            capture_output=True, text=True, timeout=5)
    assert result.returncode != 0 and link.read_text() == 'custom container'
    assert 'systemctl' not in log.read_text()
print('PASS: all app updates/stops/removal variants, installation order, and failure propagation; no live services touched')
