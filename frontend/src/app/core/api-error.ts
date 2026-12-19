import { HttpErrorResponse } from '@angular/common/http';

/** Turn any API error into one readable sentence for the user. */
export function errorMessage(error: unknown): string {
  if (!(error instanceof HttpErrorResponse)) {
    return 'Something went wrong. Please try again.';
  }
  if (error.status === 0 || (error.status === 504 && !navigator.onLine)) {
    return navigator.onLine
      ? 'Cannot reach the server. Is the backend running?'
      : 'You are offline. This needs the network: try again when you are back online.';
  }
  const detail = error.error?.detail;
  // On a server error (500 and up), add the request ID so the user can quote it
  // and we can find the exact log lines: "Something went wrong… (Reference: 3f9c…)".
  const reference = error.status >= 500 ? requestId(error) : null;
  if (typeof detail === 'string') {
    return reference ? `${detail} (Reference: ${reference})` : detail; // e.g. "Wrong email or password"
  }
  if (Array.isArray(detail)) {
    // FastAPI validation errors (422): [{ loc: [...], msg: "..." }, ...]
    return detail.map((item: { msg: string }) => item.msg).join('. ');
  }
  const fallback = `Request failed (${error.status}).`;
  return reference ? `${fallback} (Reference: ${reference})` : fallback;
}

/** The request ID from the error body, or else from the X-Request-ID response header. */
function requestId(error: HttpErrorResponse): string | null {
  const fromBody = error.error?.request_id;
  if (typeof fromBody === 'string' && fromBody) {
    return fromBody;
  }
  return error.headers?.get('X-Request-ID') ?? null;
}
