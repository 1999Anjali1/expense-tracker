// Used by `ng serve` (development).
// '/api' is passed on to the backend by proxy.conf.json, so the app and the API share one
// origin (localhost:4200). That lets the browser send the refresh cookie, just like production.
export const environment = {
  apiUrl: '/api',
};
