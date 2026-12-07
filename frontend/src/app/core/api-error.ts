import { HttpErrorResponse } from '@angular/common/http';

/** Turn any API error into one readable sentence for the user. */
export function errorMessage(error: unknown): string {
  if (!(error instanceof HttpErrorResponse)) {
    return 'Something went wrong. Please try again.';
  }
  if (error.status === 0) {
    return 'Cannot reach the server. Is the backend running?';
  }
  const detail = error.error?.detail;
  if (typeof detail === 'string') {
    return detail; // e.g. "Wrong email or password"
  }
  if (Array.isArray(detail)) {
    // FastAPI validation errors (422): [{ loc: [...], msg: "..." }, ...]
    return detail.map((item: { msg: string }) => item.msg).join('. ');
  }
  return `Request failed (${error.status}).`;
}
