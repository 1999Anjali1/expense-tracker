import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { AuthService } from '../auth.service';

@Component({ template: '' })
class EmptyPage {}

const USER = { id: 7, email: 'a@b.com', currency: 'QAR', bill_reminders: false, totp_enabled: false };
const NO_NETWORK = { status: 0, statusText: 'Unknown Error' };

describe('AuthService offline', () => {
  beforeEach(() => localStorage.clear());
  afterEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  function setup() {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([{ path: 'login', component: EmptyPage }]),
      ],
    });
    return { auth: TestBed.inject(AuthService), backend: TestBed.inject(HttpTestingController) };
  }

  function logIn(auth: AuthService, backend: HttpTestingController) {
    auth.restoreSession().subscribe();
    backend.expectOne((r) => r.url.endsWith('/auth/refresh')).flush({ access_token: 'tok', token_type: 'bearer' });
    backend.expectOne((r) => r.url.endsWith('/auth/me')).flush(USER);
    TestBed.tick();
  }

  it('saves the profile (not the token) so the app can open offline', () => {
    const { auth, backend } = setup();
    logIn(auth, backend);
    expect(JSON.parse(localStorage.getItem('offline-profile')!)).toEqual(USER);
  });

  it('opens with the saved profile when there is no network', () => {
    localStorage.setItem('offline-profile', JSON.stringify(USER));
    const { auth, backend } = setup();
    let user: unknown;
    auth.restoreSession().subscribe((u) => (user = u));
    backend.expectOne((r) => r.url.endsWith('/auth/refresh')).flush(null, NO_NETWORK);
    expect(user).toEqual(USER);
    expect(auth.offline()).toBe(true);
    expect(auth.isLoggedIn()).toBe(true);
    expect(auth.token()).toBeNull();
  });

  it('shows the login page offline when nobody was logged in on this device', () => {
    const { auth, backend } = setup();
    let user: unknown = 'not yet';
    auth.restoreSession().subscribe((u) => (user = u));
    backend.expectOne((r) => r.url.endsWith('/auth/refresh')).flush(null, NO_NETWORK);
    expect(user).toBeNull();
    expect(auth.isLoggedIn()).toBe(false);
  });

  it('does not use the saved profile when the server says the session has ended', () => {
    localStorage.setItem('offline-profile', JSON.stringify(USER));
    const { auth, backend } = setup();
    auth.restoreSession().subscribe();
    backend.expectOne((r) => r.url.endsWith('/auth/refresh')).flush(null, { status: 401, statusText: 'Unauthorized' });
    expect(auth.isLoggedIn()).toBe(false);
  });

  it('reconnect() gets a real token when the network is back', () => {
    localStorage.setItem('offline-profile', JSON.stringify(USER));
    const { auth, backend } = setup();
    auth.restoreSession().subscribe();
    backend.expectOne((r) => r.url.endsWith('/auth/refresh')).flush(null, NO_NETWORK);
    let ok: boolean | undefined;
    auth.reconnect().subscribe((result) => (ok = result));
    backend.expectOne((r) => r.url.endsWith('/auth/refresh')).flush({ access_token: 'tok', token_type: 'bearer' });
    backend.expectOne((r) => r.url.endsWith('/auth/me')).flush(USER);
    expect(ok).toBe(true);
    expect(auth.offline()).toBe(false);
    expect(auth.token()).toBe('tok');
  });

  it('reconnect() keeps trying while the network wakes up (504 from the service worker), and does not log out', () => {
    vi.useFakeTimers();
    localStorage.setItem('offline-profile', JSON.stringify(USER));
    const { auth, backend } = setup();
    auth.restoreSession().subscribe();
    backend.expectOne((r) => r.url.endsWith('/auth/refresh')).flush(null, NO_NETWORK);
    let ok: boolean | undefined;
    auth.reconnect().subscribe((result) => (ok = result));
    // The browser already says "online", but the first try still cannot go out
    backend.expectOne((r) => r.url.endsWith('/auth/refresh')).flush(null, { status: 504, statusText: 'Gateway Timeout' });
    expect(auth.isLoggedIn()).toBe(true); // NOT logged out
    vi.advanceTimersByTime(1500); // retry
    backend.expectOne((r) => r.url.endsWith('/auth/refresh')).flush({ access_token: 'tok', token_type: 'bearer' });
    backend.expectOne((r) => r.url.endsWith('/auth/me')).flush(USER);
    expect(ok).toBe(true);
    expect(auth.offline()).toBe(false);
    vi.useRealTimers();
  });

  it('reconnect() gives up quietly (still logged in, offline) if the server stays unreachable', () => {
    vi.useFakeTimers();
    localStorage.setItem('offline-profile', JSON.stringify(USER));
    const { auth, backend } = setup();
    auth.restoreSession().subscribe();
    backend.expectOne((r) => r.url.endsWith('/auth/refresh')).flush(null, NO_NETWORK);
    let ok: boolean | undefined;
    auth.reconnect().subscribe((result) => (ok = result));
    for (let attempt = 1; attempt <= 4; attempt++) {
      backend.expectOne((r) => r.url.endsWith('/auth/refresh')).flush(null, { status: 503, statusText: 'Unavailable' });
      vi.advanceTimersByTime(attempt * 1500);
    }
    expect(ok).toBe(false);
    expect(auth.isLoggedIn()).toBe(true);
    expect(auth.offline()).toBe(true);
    vi.useRealTimers();
  });

  it('reconnect() logs out if the session ended while offline', () => {
    localStorage.setItem('offline-profile', JSON.stringify(USER));
    const { auth, backend } = setup();
    auth.restoreSession().subscribe();
    backend.expectOne((r) => r.url.endsWith('/auth/refresh')).flush(null, NO_NETWORK);
    auth.reconnect().subscribe();
    backend.expectOne((r) => r.url.endsWith('/auth/refresh')).flush(null, { status: 401, statusText: 'Unauthorized' });
    expect(auth.isLoggedIn()).toBe(false);
    expect(localStorage.getItem('offline-profile')).toBeNull();
  });

  it('logging out removes the profile and the saved data from the device', async () => {
    const deleted: string[] = [];
    const cache = { keys: async () => [new Request('https://x/api/summary')], delete: async (r: Request) => deleted.push(r.url) };
    vi.stubGlobal('caches', { keys: async () => ['ngsw:/:saved-data:cache', 'ngsw:/:app:cache'], open: async () => cache });
    const { auth, backend } = setup();
    logIn(auth, backend);
    auth.logout();
    backend.expectOne((r) => r.url.endsWith('/auth/logout')).flush(null);
    await new Promise((resolve) => setTimeout(resolve));
    expect(localStorage.getItem('offline-profile')).toBeNull();
    expect(deleted).toEqual(['https://x/api/summary']); // only the saved-data cache, not the app files
    vi.unstubAllGlobals();
  });
});
