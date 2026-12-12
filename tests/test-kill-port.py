#!/usr/bin/env python3
"""Kill only our test listener, leaving a same-named process alive."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

script = Path(__file__).resolve().parents[1] / 'os/unixlike/bin' / 'kill-port'
for args in [[], ['0'], ['65536'], ['-1'], ['80junk'], ['80', '81']]:
    result = subprocess.run([str(script), *args], capture_output=True, timeout=5)
    assert result.returncode == 2, args

with tempfile.TemporaryDirectory() as directory:
    tool = Path(directory) / 'lsof'
    tool.write_text('#!/bin/sh\nexit 1\n')
    tool.chmod(0o755)
    result = subprocess.run([str(script), '8080'], env=dict(os.environ, PATH=f'{directory}:{os.environ["PATH"]}'),
                            capture_output=True, text=True, timeout=5)
    assert result.returncode == 0 and 'No visible TCP listener' in result.stdout

server = '''import socket, time
s = socket.socket()
s.bind(('127.0.0.1', 0))
s.listen()
print(s.getsockname()[1], flush=True)
time.sleep(30)
'''
children = []
try:
    for _ in range(2):
        children.append(subprocess.Popen([sys.executable, '-u', '-c', server], stdout=subprocess.PIPE, text=True))
    target_port = children[0].stdout.readline().strip()
    other_port = children[1].stdout.readline().strip()
    assert target_port.isdecimal() and other_port.isdecimal()
    result = subprocess.run([str(script), target_port], capture_output=True, text=True, timeout=5)
    assert result.returncode == 0, result.stderr
    assert children[0].wait(timeout=5) == -9
    assert children[1].poll() is None, 'Unrelated same-named process was killed'
finally:
    for child in children:
        if child.poll() is None:
            child.terminate()
        child.wait(timeout=5)
print('PASS: port validation, no listener, and PID-specific kill without affecting same-named processes')
