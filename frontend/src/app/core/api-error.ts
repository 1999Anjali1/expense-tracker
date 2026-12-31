import { HttpErrorResponse } from '@angular/common/http';

import { AR } from './i18n/ar';

/** A plain function has no I18nService: the page itself says which language it is in. */
function t(text: string): string {
  return document.documentElement.lang === 'ar' ? (AR[text] ?? text) : text;
}

/** Server messages with a name or a number in them. */
const PATTERNS: [RegExp, string][] = [
  [/^Too many failed attempts\. Try again in (\d+) minutes?\.$/, 'Too many failed attempts. Try again in {1} minute(s).'],
  [/^"(.+)" is a built-in category$/, '"{1}" is a built-in category'],
  [/^You already have a category called "(.+)"$/, 'You already have a category called "{1}"'],
  [/^You can have at most (\d+) of your own categories$/, 'You can have at most {1} of your own categories'],
  [/^You can have at most (\d+) loans$/, 'You can have at most {1} loans'],
  [/ must settle up first \(balance (.+)\)$/, 'Settle up first (balance {1})'],
  [/^This invite is for (\S+)\. Log in with that account\.$/, 'This invite is for {1}. Log in with that account.'],
];

/** The server speaks English; Arabic pages show the Arabic text where there is one. */
function fromServer(text: string): string {
  if (document.documentElement.lang !== 'ar') return text;
  if (AR[text]) return AR[text];
  for (const [pattern, key] of PATTERNS) {
    const match = pattern.exec(text);
    if (match) return AR[key].replace('{1}', match[1]);
  }
  return text;
}

/** Turn any API error into one readable sentence for the user. */
export function errorMessage(error: unknown): string {
  if (!(error instanceof HttpErrorResponse)) {
    return t('Something went wrong. Please try again.');
  }
  if (error.status === 0 || (error.status === 504 && !navigator.onLine)) {
    return navigator.onLine
      ? t('Cannot reach the server. Is the backend running?')
      : t('You are offline. This needs the network: try again when you are back online.');
  }
  const detail = error.error?.detail;
  // On a server error (500 and up), add the request ID so the user can quote it
  // and we can find the exact log lines: "Something went wrong… (Reference: 3f9c…)".
  const reference = error.status >= 500 ? requestId(error) : null;
  if (typeof detail === 'string') {
    return reference ? `${fromServer(detail)} (${t('Reference')}: ${reference})` : fromServer(detail); // e.g. "Wrong email or password"
  }
  if (Array.isArray(detail)) {
    // FastAPI validation errors (422): [{ loc: [...], msg: "..." }, ...]
    return detail.map((item: { msg: string }) => fromServer(item.msg.replace(/^Value error, /, ''))).join('. ');
  }
  const fallback = `${t('Request failed')} (${error.status}).`;
  return reference ? `${fallback} (${t('Reference')}: ${reference})` : fallback;
}

/** The request ID from the error body, or else from the X-Request-ID response header. */
function requestId(error: HttpErrorResponse): string | null {
  const fromBody = error.error?.request_id;
  if (typeof fromBody === 'string' && fromBody) {
    return fromBody;
  }
  return error.headers?.get('X-Request-ID') ?? null;
}
