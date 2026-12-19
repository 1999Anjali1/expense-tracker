import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { AuthService } from './auth.service';

@Component({ template: '' })
class EmptyPage {}

describe('AuthService session', () => {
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

  it('keeps the token in memory only, never in browser storage', () => {
    const { auth, backend } = setup();
    auth.login('a@b.com', 'secret-123').subscribe();
    backend.expectOne((r) => r.url.endsWith('/auth/login')).flush({ access_token: 'tok', token_type: 'bearer' });
    backend.expectOne((r) => r.url.endsWith('/auth/me')).flush({ id: 1, email: 'a@b.com', currency: 'QAR' });
    TestBed.tick(); // let the profile be saved (for opening the app offline)
    expect(auth.token()).toBe('tok');
    const stored = [localStorage, sessionStorage].flatMap((storage) =>
      Object.keys(storage).map((key) => storage.getItem(key) ?? ''),
    );
    expect(stored.join(' ')).not.toContain('tok'); // the profile, never the token
  });

  it('restores the session after a page reload using the refresh cookie', () => {
    const { auth, backend } = setup();
    let user: unknown;
    auth.restoreSession().subscribe((u) => (user = u));
    backend.expectOne((r) => r.url.endsWith('/auth/refresh')).flush({ access_token: 'tok', token_type: 'bearer' });
    backend.expectOne((r) => r.url.endsWith('/auth/me')).flush({ id: 1, email: 'a@b.com', currency: 'QAR' });
    expect(auth.isLoggedIn()).toBe(true);
    expect(user).toEqual({ id: 1, email: 'a@b.com', currency: 'QAR' });
  });

  it('shows the login page when there is no session to restore', () => {
    const { auth, backend } = setup();
    let user: unknown = 'not yet';
    auth.restoreSession().subscribe((u) => (user = u));
    backend.expectOne((r) => r.url.endsWith('/auth/refresh')).flush(null, { status: 401, statusText: 'Unauthorized' });
    expect(user).toBeNull();
    expect(auth.isLoggedIn()).toBe(false);
  });

  it('logout tells the server and forgets the token', () => {
    const { auth, backend } = setup();
    auth.setToken('tok');
    auth.logout();
    backend.expectOne((r) => r.url.endsWith('/auth/logout') && r.method === 'POST').flush(null);
    expect(auth.isLoggedIn()).toBe(false);
  });
});
