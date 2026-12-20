#!/usr/bin/env python3
"""Exercise the shipped download model with fake messages; never cancel real files."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('webui_patch', root / 'apps/mldonkey/patch-webui.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

# Shipped MLDownloadManager, from carlonluca/mldonkey-next (GPL-3.0, Luca Carlon).
original = '''var Nm=class extends jr{constructor(t){super(),t.lastMessage.observable.subscribe(e=>{switch(e.type){case Dt.T_DOWNLOAD_FILES:e.elements.forEach(r=>this.handleValue(r)),this.expireDownloads();break;case Dt.T_FILE_DOWNLOADED:{let r=e,n=this.getWithKey(r.downloadId);if(!n)return;n.downloaded=r.downloaded,this.expireDownloads();break}case Dt.T_FILE_INFO:this.handleValue(e.downloadElement);break}})}keyFromValue(t){return t.downloadId}expireDownloads(){for(let t of this.elements.value.values())t.downloaded>=t.size&&this.removeWithKey(t.downloadId)}};'''
patched = module.patch(original)
assert module.patch(patched) == patched
for invalid in ['unknown bundle', original + original, original.replace('expireDownloads(){', 'changed(){'),
                original + module.MARKER]:
    try:
        module.patch(invalid)
    except ValueError:
        pass
    else:
        raise AssertionError('Changed/ambiguous bundles must not be patched')

with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / 'main.js'
    path.write_text(original)
    path.chmod(0o644)
    module.apply(path)
    assert path.read_text() == patched
    assert path.stat().st_mode & 0o777 == 0o644
    backup = path.with_name('main.js.before-env')
    assert backup.read_text() == original
    module.apply(path)
    assert backup.read_text() == original
    path.write_text('unknown bundle')
    try:
        module.apply(path)
    except ValueError:
        pass
    assert path.read_text() == 'unknown bundle' and backup.read_text() == original
    assert sorted(p.name for p in path.parent.iterdir()) == ['main.js', 'main.js.before-env']

    if not shutil.which('node'):
        raise SystemExit('Node.js is required for the download model regression check')
    js = r'''
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const [original, patched] = JSON.parse(fs.readFileSync(0, 'utf8'));
const Dt = {T_DOWNLOAD_FILES: 1, T_FILE_DOWNLOADED: 2, T_FILE_INFO: 3};
// Collection contract: preserve existing objects, publish updates, prune absent snapshot IDs.
class Collection {
    constructor() {
        this.elements = {value: new Map(), observable: {next: () => {}}};
    }
    getWithKey(id) { return this.elements.value.get(id); }
    handleValue(value) {
        const old = this.getWithKey(value.downloadId);
        if (old) old.update(value);
        else this.elements.value.set(value.downloadId, value);
        this.elements.observable.next(this.elements.value);
    }
    removeWithKey(id) { this.elements.value.delete(id); }
    update(snapshot) {
        snapshot.elements.value.forEach((value, id) => {
            const old = this.getWithKey(id);
            if (old) old.update(value);
            else this.elements.value.set(id, value);
        });
        this.elements.value.forEach((_, id) => {
            if (!snapshot.elements.value.has(id)) this.elements.value.delete(id);
        });
        this.elements.observable.next(this.elements.value);
    }
}
function item(id, size, downloaded = 0n, state = 0) {
    return {downloadId: id, size, downloaded, state, update(value) { Object.assign(this, value); }};
}
function setup(source) {
    const Model = vm.runInNewContext(source + '\nNm', {jr: Collection, Dt});
    let receive;
    const model = new Model({lastMessage: {observable: {subscribe(callback) { receive = callback; }}}});
    const view = {rows: [], selected: [], renders: 0};
    model.elements.observable.next = entries => {
        view.renders++;
        view.rows = [...entries.values()].filter(item => item.state === 0 || item.state === 1);
        view.selected = view.selected.filter(item => view.rows.includes(item));
    };
    return {model, view, receive, snapshot: elements => receive({type: Dt.T_DOWNLOAD_FILES, elements})};
}
const broken = setup(original);
broken.snapshot([item(1, 0n), item(2, 100n)]);
broken.view.selected = [broken.view.rows[0]];
broken.snapshot([item(1, 0n), item(2, 100n)]);
assert.equal(broken.view.selected.length, 0, 'Reproduce zero-size selection loss before patch');
broken.snapshot([]);
assert.ok(broken.view.rows.length, 'Reproduce ghost rows after cancellation before patch');

const fixed = setup(patched);
fixed.snapshot([item(1, 0n), item(2, 100n)]);
assert.equal(fixed.view.renders, 1, 'Render a complete snapshot once, not once per file');
const selected = fixed.model.getWithKey(1);
fixed.view.selected = [selected];
for (let i=0; i<10; i++) fixed.snapshot([item(1, 0n), item(2, 100n, BigInt(i))]);
assert.equal(fixed.model.getWithKey(1), selected);
assert.deepEqual(fixed.view.selected, [selected]);
assert.equal(fixed.view.renders, 11);
fixed.snapshot([item(1, 100n, 100n), item(2, 100n, 10n)]);
assert.equal(fixed.model.getWithKey(1), selected, 'Byte counts alone must not remove active files');
assert.deepEqual(fixed.view.selected.map(item => item.downloadId), [1], 'Abort still has the selected ID');
fixed.receive({type: Dt.T_FILE_DOWNLOADED, downloadId: 2, downloaded: 20n});
assert.equal(fixed.model.getWithKey(2).downloaded, 20n);
assert.equal(fixed.view.renders, 13, 'Progress-only events publish their changes');
fixed.snapshot([item(2, 100n, 20n)]);
assert.equal(fixed.model.getWithKey(1), undefined);
assert.equal(fixed.view.selected.length, 0);
assert.deepEqual(fixed.view.rows.map(item => item.downloadId), [2]);
fixed.receive({type: Dt.T_FILE_INFO, downloadElement: item(2, 100n, 20n, 4)});
assert.equal(fixed.view.rows.length, 0, 'Cancelled state disappears from the UI');
fixed.snapshot([]);
assert.equal(fixed.model.elements.value.size, 0);
assert.equal(fixed.view.rows.length, 0);
'''
    subprocess.run(['node', '-e', js], input=json.dumps([original, patched]), text=True,
                   check=True, timeout=10)

print('PASS: flicker/selection/ghost-row reproduction, snapshot/progress fixes, patch guards and backups; no downloads touched')
