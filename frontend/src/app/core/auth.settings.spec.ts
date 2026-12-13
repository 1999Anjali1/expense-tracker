import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { AuthService } from './auth.service';

@Component({ template: '' })
class EmptyPage {}

describe('AuthService settings', () => {
  function setup() {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([{ path: 'login', component: EmptyPage }])],
    });
    return { auth: TestBed.inject(AuthService), backend: TestBed.inject(HttpTestingController) };
  }

  it('saves the currency and updates the user straight away', () => {
    const { auth, backend } = setup();
    expect(auth.currency()).toBe('QAR');
    auth.setCurrency('USD').subscribe();
    const req = backend.expectOne((r) => r.url.endsWith('/auth/me') && r.method === 'PATCH');
    expect(req.request.body).toEqual({ currency: 'USD' });
    req.flush({ id: 1, email: 'a@b.com', currency: 'USD' });
    expect(auth.currency()).toBe('USD');
    backend.verify();
  });

  it('changes the password with PUT and keeps this tab logged in with the new token', () => {
    const { auth, backend } = setup();
    auth.setToken('old-token');
    auth.changePassword('old-pass-1', 'new-pass-2').subscribe();
    const req = backend.expectOne((r) => r.url.endsWith('/auth/me/password'));
    expect(req.request.method).toBe('PUT');
    expect(req.request.body).toEqual({ current_password: 'old-pass-1', new_password: 'new-pass-2' });
    req.flush({ access_token: 'fresh-token', token_type: 'bearer' });
    expect(auth.token()).toBe('fresh-token');
  });

  it('deletes the account with the password in the body, then logs out', () => {
    const { auth, backend } = setup();
    auth.setToken('abc');
    auth.deleteAccount('my-pass-123').subscribe();
    const req = backend.expectOne((r) => r.url.endsWith('/auth/me') && r.method === 'DELETE');
    expect(req.request.body).toEqual({ password: 'my-pass-123' });
    req.flush(null);
    expect(auth.isLoggedIn()).toBe(false);
  });

  it('logs out everywhere with POST /auth/logout-all', () => {
    const { auth, backend } = setup();
    auth.setToken('abc');
    auth.logoutEverywhere().subscribe();
    backend.expectOne((r) => r.url.endsWith('/auth/logout-all') && r.method === 'POST').flush(null);
    expect(auth.isLoggedIn()).toBe(false);
  });

});
