// Lists every text the app translates, and fails if one has no Arabic version in ar.ts.
// Run: npm run check:translations   (CI runs it too)
//
// It finds:  'Text' | t     ('A' or 'B') | t     i18n.t('Text')     i18n.t(cond ? 'A' : 'B')
// It also fails on English text in a template that does not go through the translator at all,
// and knows the messages that the server sends (SERVER_TEXTS).
// It reads the menu labels, budget levels and built-in categories listed in DATA_KEYS below.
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
  'Salary', 'Freelance', 'Business', 'Investment', 'Gift', // where income comes from
  'Cash', 'Bank', 'Credit card', 'Savings', // kinds of account
  // core/api-error.ts and core/report.service.ts
  'Something went wrong. Please try again.', 'Cannot reach the server. Is the backend running?', 'Request failed', 'Reference',
  'You are offline. This needs the network: try again when you are back online.', 'Something went wrong on our side.', 'new',
  'Too many failed attempts. Try again in {1} minute(s).', '"{1}" is a built-in category', 'You already have a category called "{1}"',
  'You can have at most {1} of your own categories', 'You can have at most {1} loans', 'Settle up first (balance {1})', 'This invite is for {1}. Log in with that account.',
];

// Messages the server sends as errors; core/api-error.ts translates them.
const SERVER = new URL('../../backend/app/', import.meta.url).pathname;
function serverTexts() {
  const found = new Set();
  for (const dir of ['routers', 'services', '.']) {
    for (const name of readdirSync(join(SERVER, dir))) {
      if (!name.endsWith('.py')) continue;
      const code = readFileSync(join(SERVER, dir, name), 'utf8');
      // detail="..." and SomeError(400, "..."); a text in several pieces is joined; f"..." is skipped
      for (const m of code.matchAll(/(?:detail=|(?:Error|HouseholdError)\((?:\d+, )?)((?:"[^"\n]*"\s*)+)(?=[,)])/g)) {
        found.add([...m[1].matchAll(/"([^"]*)"/g)].map((part) => part[1]).join('').replaceAll('\\\\', '\\'));
      }
    }
  }
  return [...found];
}
/** Only for programs, or for the person who runs the app: these stay English. */
const SERVER_ENGLISH = /date_from|_SCRIPT_|_API_KEY|Apps? Script|Google |Gmail|SMS key|SECRET_KEY|the same id|original_currency/;

/** English text in a template that is not translated: <h3>Text</h3>, placeholder="Text", {{ 'Text' }}. */
function untranslated(template) {
  let html = template.replace(/<!--[\s\S]*?-->/g, '');
  const found = [];
  for (const m of html.matchAll(/\{\{([\s\S]*?)\}\}/g)) {
    if (!/\|\s*(t|money|day|date|count)\b/.test(m[1])) found.push(...literals(m[1]).filter((text) => /^[A-Z].*[a-z]/.test(text)));
  }
  for (const m of html.matchAll(/\s(?:placeholder|aria-label|title|heading|text|label|hint|alt)="([^"]*[A-Za-z]{2}[^"]*)"/g)) found.push(m[1]);
  html = html.replace(/\{\{[\s\S]*?\}\}/g, ' ');
  html = html.replace(/<(?:"[^"]*"|'[^']*'|[^<>"'])*>/g, '\n'); // the tags
  html = html.replace(/@let [^;]*;/g, '\n');
  for (let at; (at = html.search(/@[a-z]+(?: if)?\s*\(/)) >= 0; ) { // @if (...) with any brackets inside
    let end = html.indexOf('(', at);
    for (let depth = 0; end < html.length; end++) {
      if (html[end] === '(') depth++;
      if (html[end] === ')' && --depth === 0) break;
    }
    html = html.slice(0, at) + '\n' + html.slice(end + 1);
  }
  html = html.replace(/@[a-z]+/g, '\n'); // @else, @empty
  for (const line of html.split('\n')) if (/[A-Za-z]{2}/.test(line)) found.push(line.replace(/[{}]/g, '').trim());
  return found.filter((text) => !SAME_IN_BOTH.has(text));
}
const SAME_IN_BOTH = new Set(['Language', 'English', 'العربية', 'QR', 'iPhone', 'Android']);
const raw = [];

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
    if (!short.startsWith('pages/ui-kit')) untranslated(template).forEach((text) => raw.push([text, short]));
    for (const m of template.matchAll(/\|\s*t\b(?!\w)/g)) before(template, m.index).forEach((t) => note(t, short));
  }
  if (path.endsWith('.ts')) {
    for (const m of source.matchAll(/i18n\.t\(/g)) literals(firstArgument(source, m.index + m[0].length)).forEach((t) => note(t, short));
    if (/layout\.ts$|settings\.ts$|sms\.ts$/.test(short)) {
      for (const m of source.matchAll(/\b(?:label|title): '((?:[^'\\]|\\.)+)'/g)) note(m[1], short); // menu, group titles, theme choices
    }
    // Messages set in code: this.message.set('Text'), confirm(`Text`)
    if (!short.startsWith('pages/ui-kit')) {
      for (const m of source.matchAll(/(?:\.set\(|confirm\(|prompt\(|\bdone\()\s*(['`][A-Z][^'`]*\s[^'`]*['`])/g)) raw.push([m[1], short]);
    }
    const levels = source.match(/(?:LEVEL_TEXT|STATUS_TEXT|SOURCE_TEXT|\bNAMES)[^=]*=\s*\{([\s\S]*?)\};/);
    if (levels) literals(levels[1]).forEach((t) => note(t, short));
  }
}
DATA_KEYS.forEach((key) => note(key, 'data'));
serverTexts().filter((text) => text && !SERVER_ENGLISH.test(text)).forEach((text) => note(text, 'server'));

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
if (raw.length) {
  console.log(`\n${raw.length} English texts that are not translated (use | t):`);
  for (const [text, where] of raw) console.log(`  ${JSON.stringify(text)}   (${where})`);
}
if (missing.length) {
  console.log(`\n${missing.length} without Arabic:`);
  for (const [text, where] of missing) console.log(`  ${JSON.stringify(text)}   (${where})`);
}
if (raw.length || missing.length) process.exit(1);
console.log('Every text has Arabic. ✓');
