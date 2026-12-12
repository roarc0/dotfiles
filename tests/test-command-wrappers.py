#!/usr/bin/env python3
"""Exercise editor/agent helpers with fake executables and no host agents."""
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
shared = root / 'os/unixlike/bin'
assert (shared / 'vim').is_file() and not (shared / 'gpg-agent').exists()
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory).resolve()
    commands = work / 'commands'
    commands.mkdir()
    (commands / 'sh').symlink_to(shutil.which('sh'))
    log = work / 'calls'
    env = dict(os.environ, HOME=str(work), PATH=f'{shared}:{commands}', CALL_LOG=str(log))
    env.pop('GPG_AGENT_INFO', None)
    for name in ['nvim', 'vim', 'gpg-agent', 'tty']:
        command = commands / name
        command.write_text(f'#!{sys.executable}\n' + '''import json, os, sys
from pathlib import Path
name = Path(sys.argv[0]).name
with open(os.environ['CALL_LOG'], 'a') as log:
    log.write(json.dumps([name, sys.argv[1:], os.environ.get('GPG_AGENT_INFO')]) + '\\n')
if name == 'gpg-agent': print('GPG_AGENT_INFO=test-agent:1:1; export GPG_AGENT_INFO;')
if name == 'tty': print('/dev/test-tty')
sys.exit(int(os.environ.get('TOOL_STATUS', '0')))
''')
        command.chmod(0o755)
    def run(name, *args, status='0'):
        log.write_text('')
        result = subprocess.run([str(shared / name), *args], env=dict(env, TOOL_STATUS=status),
                                capture_output=True, text=True, timeout=5)
        calls = [json.loads(line) for line in log.read_text().splitlines()]
        return result, calls
    result, calls = run('vim', 'two words', '', '*', status='23')
    assert result.returncode == 23 and calls[0][:2] == ['nvim', ['two words', '', '*']], (result, calls)
    (commands / 'nvim').unlink()
    result, calls = run('vim', 'file', status='17')
    assert result.returncode == 17 and calls[0][:2] == ['vim', ['file']], (result, calls)
    # A second path to the wrapper must be skipped as well.
    alias_dir = work / 'alias'
    alias_dir.mkdir()
    (alias_dir / 'vim').symlink_to(shared / 'vim')
    env['PATH'] = f'{shared}:{alias_dir}:{commands}'
    result, calls = run('vim', 'file')
    assert result.returncode == 0 and calls[0][:2] == ['vim', ['file']], (result, calls)
    (commands / 'vim').unlink()
    result, calls = run('vim')
    assert result.returncode == 127 and not calls, result
    assert 'neither Neovim nor another Vim' in result.stderr
    result, calls = run('gpg-agent-start')
    assert result.returncode == 0, result
    assert calls == [['gpg-agent', ['--daemon', '--write-env-file', str(work / '.gpg-agent-info')], None],
                     ['tty', [], 'test-agent:1:1']], calls
    result, calls = run('gpg-agent-start', status='19')
    assert result.returncode == 19 and len(calls) == 1, (result, calls)
    with socket.socket(socket.AF_UNIX) as agent:
        endpoint = work / 'socket'
        agent.bind(str(endpoint))
        info = str(endpoint) + ':1:1'
        (work / '.gpg-agent-info').write_text(f'GPG_AGENT_INFO="{info}"\n')
        result, calls = run('gpg-agent-start')
        assert result.returncode == 0 and calls == [['tty', [], info]], (result, calls)
print('PASS: wrappers avoid command collisions, preserve arguments/status, and reuse existing agent sockets')
