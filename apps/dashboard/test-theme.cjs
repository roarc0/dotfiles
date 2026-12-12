const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const scripts = [...fs.readFileSync(`${__dirname}/index.html`, 'utf8')
  .matchAll(/<script>([\s\S]*?)<\/script>/g)].map(match => match[1]);

function render(saved, blocked = false) {
  const selector = { addEventListener(name, callback) { this[name] = callback; } };
  const storage = { value: saved };
  const document = { documentElement: { dataset: {} }, getElementById: () => selector };
  const context = vm.createContext({ document,
    localStorage: {
      getItem() { if (blocked) throw Error('Storage blocked'); return storage.value; },
      setItem(key, value) { assert.equal(key, 'pulse-theme'); if (blocked) throw Error('Storage blocked'); storage.value = value; },
    },
  });
  scripts.forEach(script => vm.runInContext(script, context));
  return { document, selector, storage };
}

for (const saved of [null, 'dark', 'invalid']) {
  assert.equal(render(saved).document.documentElement.dataset.theme, 'cyberpunk');
}
for (const theme of ['cyberpunk', 'souls', 'midnight', 'light']) {
  const page = render(null);
  page.selector.value = theme;
  page.selector.change();
  assert.equal(page.document.documentElement.dataset.theme, theme);
  assert.equal(page.storage.value, theme);
  assert.equal(render(page.storage.value).selector.value, theme);
}
const blocked = render(null, true);
blocked.selector.value = 'souls';
blocked.selector.change();
assert.equal(blocked.document.documentElement.dataset.theme, 'souls');
blocked.selector.value = 'invalid';
blocked.selector.change();
assert.equal(blocked.document.documentElement.dataset.theme, 'souls');
console.log('PASS: all themes, legacy fallback, persistence, invalid values, and blocked storage');
