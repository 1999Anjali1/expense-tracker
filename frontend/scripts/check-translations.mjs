// Lists every text the app translates, and fails if one has no Arabic version in ar.ts.
// Run: npm run check:translations   (CI runs it too)
//
// It finds:  'Text' | t     ('A' or 'B') | t     i18n.t('Text')     i18n.t(cond ? 'A' : 'B')
// and the menu labels, budget levels and built-in categories listed in DATA_KEYS below.
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';

const APP = new URL('../src/app/', import.meta.url).pathname;
const DATA_KEYS = [
  // values that come from data, translated where they are shown
  'Food', 'Transport', 'Bills', 'Shopping', 'Health', 'Other',
  'OK', 'WARNING', 'OVER_BUDGET', 'NO_BUDGET',
  'amount', 'shop', 'date', // what a receipt scan found (expenses page)
  // why a bank SMS was not added (sent by the server: backend/app/services/sms_*.py)
  'Empty message', 'One-time password', 'Declined or failed payment', 'Advertisement',
  'No amount in the message', 'Could not tell if this is a payment', 'No amount found',
  'ATM cash withdrawal: add it as an expense if you like', 'Refund in another currency: add it yourself',
  'Money received in another currency: add it yourself', 'Card bill payment (money between your own accounts)',
  'Removed by you',
];

function files(dir) {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? files(path) : [path];
  });
}

/** The quoted strings in a piece of code ('it\'s' allowed). */
function literals(code) {
  return [...code.matchAll(/(===|!==|==|!=)?\s*'((?:[^'\\]|\\.)*)'/g)]
    .filter((m) => !m[1]) // 'dark' in  theme() === 'dark'  is a value, not a text
    .map((m) => m[2].replace(/\\'/g, "'").replace(/\\\\/g, '\\'));
}

/** The text just before position `end`: a quoted string, or a whole (...) group. */
function before(source, end) {
  let i = end - 1;
  while (/\s/.test(source[i])) i--;
  if (source[i] === "'") {
    let j = i - 1;
    while (j >= 0 && !(source[j] === "'" && source[j - 1] !== '\\')) j--;
    return literals(source.slice(j, i + 1));
  }
  if (source[i] === ')') {
    let depth = 0;
    for (let j = i; j >= 0; j--) {
      if (source[j] === ')') depth++;
      if (source[j] === '(') depth--;
      if (depth === 0) return literals(source.slice(j, i + 1));
    }
  }
  return [];
}

/** The first argument of i18n.t( ... ), up to the first comma outside brackets. */
function firstArgument(source, start) {
  let depth = 0;
  let quoted = false;
  for (let i = start; i < source.length; i++) {
    const c = source[i];
    if (c === "'" && source[i - 1] !== '\\') quoted = !quoted;
    if (quoted) continue;
    if ('([{'.includes(c)) depth++;
    if (')]}'.includes(c)) {
      if (depth === 0) return source.slice(start, i);
      depth--;
    }
    if (c === ',' && depth === 0) return source.slice(start, i);
  }
  return '';
}

const used = new Map(); // text -> first place it is used
const note = (text, where) => text.trim() && !used.has(text) && used.set(text, where);

for (const path of files(APP)) {
  if (path.endsWith('.spec.ts') || path.includes('/i18n/')) continue;
  const source = readFileSync(path, 'utf8');
  const short = path.slice(APP.length);
  // Templates: .html files, and inline `template:` in components (e.g. shared/ui)
  const template = path.endsWith('.html') ? source : (source.match(/template:\s*`([\s\S]*?)`/) ?? [])[1];
  if (template) {
    for (const m of template.matchAll(/\|\s*t\b(?!\w)/g)) before(template, m.index).forEach((t) => note(t, short));
  }
  if (path.endsWith('.ts')) {
    for (const m of source.matchAll(/i18n\.t\(/g)) literals(firstArgument(source, m.index + m[0].length)).forEach((t) => note(t, short));
    if (/layout\.ts$|settings\.ts$|sms\.ts$/.test(short)) {
      for (const m of source.matchAll(/\b(?:label|title): '((?:[^'\\]|\\.)+)'/g)) note(m[1], short); // menu, group titles, theme choices
    }
    const levels = source.match(/LEVEL_TEXT[^=]*=\s*\{([\s\S]*?)\};/);
    if (levels) literals(levels[1]).forEach((t) => note(t, short));
  }
}
DATA_KEYS.forEach((key) => note(key, 'data'));

const { AR } = await import(new URL('../src/app/core/i18n/ar.ts', import.meta.url), { with: { type: 'module' } }).catch(
  async () => {
    // Node cannot import .ts: read the object literal instead
    const text = readFileSync(new URL('../src/app/core/i18n/ar.ts', import.meta.url), 'utf8');
    const body = text.slice(text.indexOf('{', text.indexOf('AR')), text.lastIndexOf('}') + 1);
    return { AR: Function(`return (${body});`)() };
  },
);

const missing = [...used].filter(([text]) => !(text in AR));
const unused = Object.keys(AR).filter((key) => !used.has(key));
console.log(`${used.size} texts are translated in the app; ${Object.keys(AR).length} have Arabic.`);
if (unused.length) console.log(`Not used any more (can be removed): ${unused.map((k) => JSON.stringify(k)).join(', ')}`);
if (missing.length) {
  console.log(`\n${missing.length} without Arabic:`);
  for (const [text, where] of missing) console.log(`  ${JSON.stringify(text)}   (${where})`);
  process.exit(1);
}
console.log('Every text has Arabic. ✓');
