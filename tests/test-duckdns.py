#!/usr/bin/env python3
"""Exercise DuckDNS updates and service setup without DNS changes or real timers."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    log = work / 'curl.json'
    curl = work / 'curl'
    curl.write_text('''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
Path(os.environ['DUCK_TEST_LOG']).write_text(json.dumps({'args':sys.argv[1:],'stdin':sys.stdin.read()}))
print(os.environ.get('DUCK_TEST_RESPONSE','OK'))
sys.exit(int(os.environ.get('DUCK_TEST_EXIT','0')))
''')
    curl.chmod(0o755)
    env = dict(os.environ, PATH=f'{work}:{os.environ["PATH"]}',
               DUCKDNS_DOMAIN='example,second', DUCKDNS_TOKEN='test-only-placeholder', DUCK_TEST_LOG=str(log))
    for response, code, expected in [('OK', '0', 0), ('KO', '0', 1), ('', '7', 7)]:
        result = subprocess.run([str(root / 'bin' / 'duckdns')],
                                env=dict(env, DUCK_TEST_RESPONSE=response, DUCK_TEST_EXIT=code),
                                capture_output=True, text=True, timeout=5)
        assert result.returncode == expected, result
        request = json.loads(log.read_text())
        assert '--fail' in request['args'] and '-k' not in request['args']
        assert request['args'][:2] == ['--config', '-']
        assert 'test-only-placeholder' not in ' '.join(request['args']) + result.stdout + result.stderr
        assert 'https://www.duckdns.org/update?domains=example,second&token=test-only-placeholder&ip=' in request['stdin']
    for field, value in [('DUCKDNS_TOKEN', ''), ('DUCKDNS_TOKEN', 'bad\nurl=evil'),
                         ('DUCKDNS_DOMAIN', ''), ('DUCKDNS_DOMAIN', 'example&clear=true')]:
        log.unlink(missing_ok=True)
        result = subprocess.run([str(root / 'bin' / 'duckdns')], env=dict(env, **{field:value}), capture_output=True, timeout=5)
        assert result.returncode == 2 and not log.exists()

    if sys.platform != 'linux':
        print('PASS: DuckDNS updater checks; SKIP: Linux-only systemd installer')
        raise SystemExit(0)
    systemctl = work / 'systemctl'
    systemctl.write_text('#!/bin/sh\n[ "$*" = "--user daemon-reload" ]\n')
    systemctl.chmod(0o755)
    test_home = work / 'home'
    units = test_home / '.config/systemd/user'
    units.mkdir(parents=True)
    custom = units / 'duckdns.service'
    custom.write_text('existing unit\n')
    config = test_home / '.config/duckdns/duckdns.env'
    for _, entry in enumerate(['setup/system/setup-duckdns.sh', 'setup/setup-duckdns.sh']):
        result = subprocess.run([str(root / entry)],
                                env=dict(env, HOME=str(test_home)), capture_output=True, text=True, timeout=5)
        assert result.returncode == 0, result.stderr
        assert custom.resolve() == root / 'dotfiles/systemd/user/duckdns.service'
        assert (units / 'duckdns.service.before-env').read_text() == 'existing unit\n'
        assert config.stat().st_mode & 0o777 == 0o600
        if _ == 0:
            config.write_text('preserve existing credentials\n')
    assert config.read_text() == 'preserve existing credentials\n'
    assert not list(units.glob('*.~*~')), 'Unchanged setup made redundant backups'
print('PASS: verified-TLS request, API failures, credential isolation, input validation, and repeatable inactive setup')
