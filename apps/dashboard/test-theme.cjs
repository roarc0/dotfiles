const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const scripts = [...fs.readFileSync(`${__dirname}/index.html`, 'utf8')
  .matchAll(/<script>([\s\S]*?)<\/script>/g)].map(match => match[1]);

function render(saved, systemDark = false, blocked = false) {
  const elements = Object.fromEntries(['theme-toggle', 'theme-label', 'theme-icon'].map(id => [id, {
    setAttribute(name, value) { this[name] = value; },
    addEventListener(name, callback) { this[name] = callback; },
  }]));
  const storage = { value: saved };
  const document = { documentElement: { dataset: {} }, getElementById: id => elements[id] };
  const context = vm.createContext({ document, matchMedia: () => ({ matches: systemDark }),
    localStorage: {
      getItem() { if (blocked) throw Error('Storage blocked'); return storage.value; },
      setItem(key, value) { assert.equal(key, 'pulse-theme'); if (blocked) throw Error('Storage blocked'); storage.value = value; },
    },
  });
  scripts.forEach(script => vm.runInContext(script, context));
  return { document, elements, storage };
}

assert.equal(render(null).document.documentElement.dataset.theme, 'light');
assert.equal(render(null, true).document.documentElement.dataset.theme, 'dark');
assert.equal(render('light', true).document.documentElement.dataset.theme, 'light');
assert.equal(render('invalid', true).document.documentElement.dataset.theme, 'dark');
const page = render('light');
page.elements['theme-toggle'].click();
assert.equal(page.document.documentElement.dataset.theme, 'dark');
assert.equal(page.storage.value, 'dark');
assert.equal(page.elements['theme-toggle']['aria-label'], 'Switch to light theme');
assert.equal(page.elements['theme-icon'].href, '#sun');
assert.equal(render(page.storage.value).document.documentElement.dataset.theme, 'dark');
const blocked = render(null, true, true);
blocked.elements['theme-toggle'].click();
assert.equal(blocked.document.documentElement.dataset.theme, 'light');
console.log('PASS: theme defaults, persistence, toggle accessibility, and blocked storage');
