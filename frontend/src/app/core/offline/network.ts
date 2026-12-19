import { HttpErrorResponse } from '@angular/common/http';

/**
 * True when a request failed because there is no network, not because the server said no.
 * - status 0: the browser could not reach the server at all.
 * - With the service worker, a request that cannot go out comes back as 504 from the worker,
 *   so while the device is offline any error counts as "no network".
 */
export function isNetworkError(error: unknown): boolean {
  if (!(error instanceof HttpErrorResponse)) return false;
  return error.status === 0 || !navigator.onLine;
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
