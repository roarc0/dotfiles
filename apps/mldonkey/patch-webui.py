#!/usr/bin/env python3
"""Run inside the container to fix mldonkey-next's download snapshot handling."""
from pathlib import Path
import os
import shutil
import tempfile

MARKER = '/* env: stable download snapshots */'
# shortcut: these guarded snippets match the shipped bundle; review on upstream bundle changes.
REPLACEMENTS = (
    ('case Dt.T_DOWNLOAD_FILES:e.elements.forEach(r=>this.handleValue(r)),this.expireDownloads();break;',
     'case Dt.T_DOWNLOAD_FILES:this.update({elements:{value:new Map(e.elements.map(r=>[r.downloadId,r]))}});break;'),
    ('expireDownloads(){for(let t of this.elements.value.values())t.downloaded>=t.size&&this.removeWithKey(t.downloadId)}',
     'expireDownloads(){this.elements.observable.next(this.elements.value)}'),
)


def patch(source):
    if MARKER in source:
        if not all(source.count(new) == 1 and old not in source for old, new in REPLACEMENTS):
            raise ValueError('Web UI patch marker exists but patched code does not match')
        return source
    for old, new in REPLACEMENTS:
        if source.count(old) != 1:
            raise ValueError('Unknown mldonkey-next bundle; review the web UI patch before applying')
        source = source.replace(old, new, 1)
    return source + '\n' + MARKER + '\n'


def apply(path):
    source = path.read_text()
    result = patch(source)
    if result == source:
        return
    backup = path.with_name(path.name + '.before-env')
    if not backup.exists():
        shutil.copy2(path, backup)
    # Replace atomically so concurrent HTTP requests cannot receive a partial bundle.
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(result)
            stream.flush()
            shutil.copymode(path, temporary)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


if __name__ == '__main__':
    apply(Path('/usr/bin/dist/mldonkey-next-frontend/browser/main.js'))
    print('mldonkey-next: stable download list patch applied')
