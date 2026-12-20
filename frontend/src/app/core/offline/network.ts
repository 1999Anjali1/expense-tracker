import { HttpErrorResponse } from '@angular/common/http';

/** 502/503/504: the server (or the service worker, or Render's proxy) could not be reached. */
const UNREACHABLE = [502, 503, 504];

/**
 * True when a request failed because the server could not be reached, not because it said no.
 * - status 0: the browser could not reach the server at all.
 * - 504 from the service worker: the request could not go out. Right after the network comes
 *   back the browser already says "online" while this can still happen, so 502/503/504 always
 *   count as "no network yet", whatever navigator.onLine says.
 * - while the device is offline, any error counts.
 */
export function isNetworkError(error: unknown): boolean {
  if (!(error instanceof HttpErrorResponse)) return false;
  return error.status === 0 || UNREACHABLE.includes(error.status) || !navigator.onLine;
}

/** True only when the server itself says the login is no longer valid (never for network trouble). */
export function isSessionEnded(error: unknown): boolean {
  return error instanceof HttpErrorResponse && (error.status === 401 || error.status === 403);
}

/** Remove the saved API answers (offline copies) from this device, e.g. when logging out. */
export async function clearSavedData(): Promise<void> {
  if (typeof caches === 'undefined') return;
  for (const name of await caches.keys()) {
    if (!name.includes('saved-data')) continue;
    // Empty the cache instead of deleting it: the service worker keeps using the same cache object
    const cache = await caches.open(name);
    for (const request of await cache.keys()) await cache.delete(request);
  }
}
