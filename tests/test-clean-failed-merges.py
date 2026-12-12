#!/usr/bin/env python3
"""Exercise stale merge cleanup against disposable VDB and tracker fixtures."""
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import runpy
import tempfile
from types import SimpleNamespace

from portage.dep import match_from_list

script = Path(__file__).resolve().parents[1] / 'os/gentoo/bin/clean-failed-merges'
clean = runpy.run_path(str(script))['clean_failed_merges']

with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    vdb = root / 'var/db/pkg'
    state = root / 'var/lib/portage'
    state.mkdir(parents=True)
    tracking = state / 'failed-merges'
    records = []
    installed = []
    available = set()
    retained = []
    for package, kind in [
        ('gentoolkit', 'empty'), ('nautilus', 'absent'),
        ('incomplete', 'nonempty'), ('available', 'in-repository'),
        ('uninstalled', 'no-install'), ('oldinstall', 'install-before-failure'),
        ('downgraded', 'older-version'), ('symlinked', 'symlink'),
    ]:
        marker = f'app-test/-MERGING-{package}-1'
        path = vdb / marker
        path.parent.mkdir(parents=True, exist_ok=True)
        if kind != 'absent':
            path.mkdir()
            if kind == 'nonempty':
                (path / 'CONTENTS').write_text('preserve this\n')
            elif kind == 'symlink':
                path.rmdir()
                target = root / 'outside-vdb'
                target.mkdir()
                path.symlink_to(target, target_is_directory=True)
            os.utime(path, (100, 100), follow_symlinks=False)
        record = f'{marker} 100\n'
        if kind != 'empty':
            records.append(record)
        if kind != 'no-install':
            version = 0 if kind == 'older-version' else 2
            cpv = f'app-test/{package}-{version}'
            installed.append(cpv)
            (vdb / cpv).mkdir()
            timestamp = 50 if kind == 'install-before-failure' else 300
            os.utime(vdb / cpv, (timestamp, timestamp))
        if kind == 'in-repository':
            available.add(f'app-test/{package}-1')
        if kind not in ['empty', 'absent']:
            retained.append(record)
    # Malformed package names and paths must be kept, never used for deletion.
    invalid = ['../-MERGING-outside-1 100\n', '/var/db/pkg/app-test/-MERGING-absolute-1 100\n',
               'app-test/-MERGING-invalid 100\n']
    records.extend(invalid)
    retained.extend(invalid)
    tracking.write_text(''.join(records))
    tracking.chmod(0o640)
    vardb = SimpleNamespace(match=lambda atom: match_from_list(atom, installed))
    portdb = SimpleNamespace(cpv_exists=lambda cpv: cpv in available)
    with redirect_stdout(io.StringIO()) as output:
        clean(root, vardb, portdb)
    assert 'gentoolkit-1' in output.getvalue() and 'nautilus-1' in output.getvalue()
    assert not (vdb / 'app-test/-MERGING-gentoolkit-1').exists()
    assert tracking.read_text() == ''.join(retained)
    assert tracking.stat().st_mode & 0o777 == 0o640
    backup, = state.glob('failed-merges-backup-*')
    assert backup.stat().st_mode & 0o777 == 0o700
    assert (backup / 'failed-merges').read_text() == ''.join(records)
    assert (backup / 'vdb/app-test/-MERGING-gentoolkit-1').is_dir()
    assert (vdb / 'app-test/-MERGING-incomplete-1/CONTENTS').read_text() == 'preserve this\n'
    assert (root / 'outside-vdb').is_dir()
    assert all((vdb / cpv).is_dir() for cpv in installed)
    with redirect_stdout(io.StringIO()):
        clean(root, vardb, portdb)
    assert len(list(state.glob('failed-merges-backup-*'))) == 1
    tracking.write_text('broken line with too many fields\n')
    try:
        clean(root, vardb, portdb)
    except ValueError:
        pass
    else:
        raise AssertionError('Malformed tracker must stop cleanup')
    assert tracking.read_text() == 'broken line with too many fields\n'

print('PASS: stale records backed up; unresolved/nonempty/recent/symlink records retained; idempotent cleanup')
