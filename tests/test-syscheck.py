#!/usr/bin/env python3
"""Exercise systemd diagnostics with fake managers; reject every mutating command."""
import os
from pathlib import Path
import subprocess
import tempfile

script = Path(__file__).resolve().parents[1] / 'os' / 'linux' / 'bin' / 'syscheck'
mock = r'''#!/usr/bin/env python3
import os, sys
from pathlib import Path
args = sys.argv[1:]
user = '--user' in args
scope = 'user' if user else 'system'
args = [a for a in args if a not in ['--system', '--user'] and not a.startswith('--machine=')]
scenario = os.environ['SYSCHECK_SCENARIO']
with open(os.environ['SYSCHECK_CALLS'], 'a') as log:
    log.write(Path(sys.argv[0]).name + ' ' + ' '.join(sys.argv[1:]) + '\n')
if Path(sys.argv[0]).name == 'loginctl':
    assert args[0] == 'show-user', args
    print('no' if scenario == 'findings' else 'yes')
    sys.exit(0)
assert args[0] in ['show', 'list-units', 'list-unit-files', 'is-active'], args
if args[0] == 'show' and '--property=Version' in args:
    if scenario == 'no-user' and user:
        sys.exit(1)
    print('262')
elif scenario == 'query-error':
    sys.exit(1)
elif args[0] == 'list-units':
    if scenario == 'findings':
        print(f'{scope}-broken.service loaded failed failed Test service')
elif args[0] == 'show' and '--property=Result' in args:
    print('exit-code')
elif args[0] == 'show' and '--property=Id,LoadState,NeedDaemonReload' in args:
    # Deliberately put Id last: property order is not guaranteed.
    if scenario == 'findings':
        print('NeedDaemonReload=yes\nLoadState=bad-setting\nId=invalid.service')
    else:
        print('NeedDaemonReload=no\nLoadState=loaded\nId=valid.service')
elif args[0] == 'list-unit-files':
    print('backup.timer enabled enabled')
elif args[0] == 'is-active':
    sys.exit(1 if scenario == 'findings' else 0)
elif args[0] == 'show' and '--property=Id,SourcePath,ActiveState,Restart,NRestarts' in args:
    if user:
        policy = 'no' if scenario == 'findings' else 'on-failure'
        print(f'Restart={policy}\nActiveState=active\nNRestarts=0\nSourcePath={os.environ["SYSCHECK_QUADLET"]}\nId=app.service')
        print(f'\nRestart=no\nActiveState=inactive\nNRestarts=0\nSourcePath={os.environ["SYSCHECK_QUADLET"]}\nId=stopped.service')
else:
    raise AssertionError(args)
'''

with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    for name in ['systemctl', 'loginctl']:
        command = work / name
        command.write_text(mock)
        command.chmod(0o755)
    quadlet = work / 'app.container'
    quadlet.write_text('[Container]\nAutoUpdate=registry\n')
    for scenario in ['healthy', 'findings', 'no-user', 'query-error']:
        for fix in [False, True]:
            calls = work / 'calls'
            calls.write_text('')
            env = dict(os.environ, PATH=f'{work}:{os.environ["PATH"]}',
                       SYSCHECK_SCENARIO=scenario, SYSCHECK_CALLS=str(calls),
                       SYSCHECK_QUADLET=str(quadlet))
            result = subprocess.run([str(script), '--category', 'systemd'] + (['--fix'] if fix else []),
                                    env=env, text=True, capture_output=True, timeout=10)
            assert result.returncode == 0, (scenario, result.stderr, result.stdout)
            out = result.stdout
            assert 'Mode: READ-ONLY' in out
            assert 'run with --fix' not in out and 'as root' not in out
            assert 'stopped.service has no automatic recovery' not in out
            if scenario == 'healthy':
                assert 'System looks good.' in out
                assert 'restart policy is on-failure' in out
                assert 'lingering enabled' in out
            elif scenario == 'findings':
                for expected in ['system-broken.service failed', 'user-broken.service failed',
                                 'invalid configuration', 'daemon-reload is needed',
                                 'backup.timer is enabled but not active', 'no automatic recovery',
                                 'lingering disabled', 'podman-auto-update.timer is inactive']:
                    assert expected in out, (expected, out)
            elif scenario == 'no-user':
                assert 'user manager unavailable' in out
                assert 'user: no failed units' not in out
            else:
                assert out.count('unable to inspect') == 8, out
                assert 'System looks good.' not in out
            assert 'Traceback' not in result.stderr, result.stderr
            # The mock rejects mutation verbs, and no privileged helper is needed.
            assert all(line.startswith(('systemctl ', 'loginctl ')) for line in calls.read_text().splitlines())

print('PASS: healthy/failing/unavailable managers, timers, Quadlets, lingering; --fix remains read-only')
