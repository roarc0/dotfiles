#!/usr/bin/env python3
"""Tracking treats paths literally and refuses credential stores; all files are disposable."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory).resolve()
    repo, home = work / 'repo', work / 'home'
    home.mkdir()
    shutil.copytree(root / 'lib', repo / 'lib')
    env = dict(os.environ, HOME=str(home), ENV_HOME=str(repo))
    def track(source, answer=''):
        return subprocess.run(['bash', str(root / 'os/unixlike/bin/dotfiles-track-config'), str(source)],
                              env=env, input=answer, text=True, capture_output=True, timeout=5)

    marker = work / 'executed'
    assert track(f'$(touch {marker})/missing').returncode != 0
    assert not marker.exists()
    for store in ['.ssh', '.gnupg', '.aws', '.azure', '.kube', '.docker', '.config/gcloud']:
        source = home / store
        source.mkdir(parents=True)
        (source / 'credential').write_text('dummy')
        for path in [source, source / 'credential', str(source) + '/.']:
            assert track(path).returncode != 0, path
        assert (source / 'credential').read_text() == 'dummy'
    alias = home / 'innocent-name'
    alias.symlink_to(home / '.ssh', target_is_directory=True)
    assert track(alias).returncode != 0
    assert track(home).returncode != 0
    assert track(home / '.config').returncode != 0
    assert track(repo).returncode != 0

    source = home / '.config/app with spaces;literal'
    source.mkdir()
    (source / 'settings').write_text('new settings')
    dest = repo / 'dotfiles/config' / source.name
    dest.mkdir(parents=True)
    (dest / 'settings').write_text('old settings')
    assert track(source, 'n\n').returncode != 0
    assert (source / 'settings').read_text() == 'new settings'
    assert track(source, 'y\n').returncode == 0
    assert source.is_symlink() and source.resolve() == dest
    backups = list(dest.parent.glob(source.name + '.before-env.*/original/settings'))
    assert len(backups) == 1 and backups[0].read_text() == 'old settings'
    assert track(source).returncode == 0
    assert track(dest).returncode != 0

print('PASS: literal paths, credential-store rejection, overwrite refusal, backups and repeated tracking')
