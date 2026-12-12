#!/usr/bin/env python3
"""Check relocated service installers from an unrelated cwd without changing the host."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
mock = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
command = Path(sys.argv[0]).name
if command == 'cp':
    source = Path(sys.argv[1])
    assert source.is_absolute() and source.is_file(), source
with open(os.environ['SETUP_CALLS'], 'a') as log:
    log.write(json.dumps([command, *sys.argv[1:]]) + '\n')
'''
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    for name in ['cp', 'mkdir', 'chmod', 'systemctl']:
        command = work / name
        command.write_text(mock)
        command.chmod(0o755)
    for service in ['nethealth', 'vpnhealth']:
        log = work / 'calls'
        log.write_text('')
        result = subprocess.run(['bash', str(root / 'setup' / 'systemd' / f'setup-{service}.sh')],
                                cwd=work, env=dict(os.environ, PATH=f'{work}:{os.environ["PATH"]}', SETUP_CALLS=str(log)),
                                capture_output=True, text=True, timeout=5)
        assert result.returncode == 0 and not result.stderr, result.stderr
        calls = [json.loads(line) for line in log.read_text().splitlines()]
        copies = [call for call in calls if call[0] == 'cp']
        assert copies == [
            ['cp', str(root / 'setup' / 'systemd' / f'{service}.service'), '/etc/systemd/system/'],
            ['cp', str(root / 'setup' / 'systemd' / f'{service}.timer'), '/etc/systemd/system/'],
            ['cp', str(root / 'setup' / 'systemd' / f'{service}.sh'), '/usr/local/bin'],
        ], copies
        assert calls[-1] == ['systemctl', 'enable', f'{service}.service', f'{service}.timer']
print('PASS: system service installers locate their sources from any working directory')
