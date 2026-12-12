const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
let rule;
vm.runInNewContext(fs.readFileSync(`${__dirname}/../os/linux/setup/system/49-media-disk.rules`, 'utf8'), {
  polkit: { addRule: callback => { rule = callback; }, Result: { YES: 'yes' } },
});
const user = { user: 'roarc', local: true, active: true };
const cases = [
  ['21e03aa8-02fd-4207-b694-98bbbf36265e', ['encrypted-unlock', 'encrypted-unlock-system']],
  ['0f587967-4943-4732-94c8-6112433b1f0a', ['filesystem-mount', 'filesystem-mount-system', 'filesystem-fstab']],
];
for (const [uuid, actions] of cases) {
  for (const action of actions) {
    const request = { id: `org.freedesktop.udisks2.${action}`, lookup: key => key === 'id.uuid' ? uuid : undefined };
    assert.equal(rule(request, user), 'yes');
    for (const other of [{ ...user, user: 'other' }, { ...user, local: false }, { ...user, active: false }]) {
      assert.equal(rule(request, other), undefined);
    }
    assert.equal(rule({ ...request, lookup: () => 'another-disk' }, user), undefined);
    assert.equal(rule({ ...request, lookup: () => undefined }, user), undefined);
  }
  for (const action of ['modify-device', 'encrypted-change-passphrase', 'filesystem-mount-other-user', 'open-device']) {
    assert.equal(rule({ id: `org.freedesktop.udisks2.${action}`, lookup: () => uuid }, user), undefined);
  }
}
console.log('PASS: media policy permits only the named user, active local session, specific UUIDs and mount/unlock actions');
