import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { AuthService } from './auth.service';
import { LoginResult } from './models';

const USER = { id: 1, email: 'a@b.com', currency: 'QAR', bill_reminders: false, totp_enabled: true };

describe('AuthService two-factor login', () => {
  function setup() {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])] });
    return { auth: TestBed.inject(AuthService), backend: TestBed.inject(HttpTestingController) };
  }

  it('stops after the password when a code is needed, then finishes with the code', () => {
    const { auth, backend } = setup();
    let result: LoginResult | undefined;
    auth.login('a@b.com', 'secret-123').subscribe((r) => (result = r));
    backend.expectOne((r) => r.url.endsWith('/auth/login')).flush({ two_factor_required: true, challenge: 'ch-1' });
    expect(result).toEqual({ twoFactor: true, challenge: 'ch-1' });
    expect(auth.isLoggedIn()).toBe(false); // no token yet

    auth.loginWithCode('ch-1', '123456').subscribe();
    const second = backend.expectOne((r) => r.url.endsWith('/auth/login/2fa'));
    expect(second.request.body).toEqual({ challenge: 'ch-1', code: '123456' });
    second.flush({ access_token: 'tok', token_type: 'bearer' });
    backend.expectOne((r) => r.url.endsWith('/auth/me')).flush(USER);
    expect(auth.isLoggedIn()).toBe(true);
    backend.verify();
  });

  it('logs straight in when two-factor login is off', () => {
    const { auth, backend } = setup();
    let result: LoginResult | undefined;
    auth.login('a@b.com', 'secret-123').subscribe((r) => (result = r));
    backend.expectOne((r) => r.url.endsWith('/auth/login')).flush({ access_token: 'tok', token_type: 'bearer' });
    backend.expectOne((r) => r.url.endsWith('/auth/me')).flush({ ...USER, totp_enabled: false });
    expect(result?.twoFactor).toBe(false);
    expect(auth.token()).toBe('tok');
  });
});
