import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { AuthService } from './auth.service';

describe('AuthService email features', () => {
  function setup() {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
    });
    return { auth: TestBed.inject(AuthService), backend: TestBed.inject(HttpTestingController) };
  }

  it('asks for a reset link and sets a new password', () => {
    const { auth, backend } = setup();
    auth.forgotPassword('a@b.com').subscribe();
    expect(backend.expectOne((r) => r.url.endsWith('/auth/forgot-password')).request.body).toEqual({
      email: 'a@b.com',
    });
    auth.resetPassword('tok-123', 'new-pass-1').subscribe();
    expect(backend.expectOne((r) => r.url.endsWith('/auth/reset-password')).request.body).toEqual({
      token: 'tok-123',
      new_password: 'new-pass-1',
    });
  });

  it('turns bill reminders on and updates the user', () => {
    const { auth, backend } = setup();
    auth.setBillReminders(true).subscribe();
    const req = backend.expectOne((r) => r.url.endsWith('/auth/me') && r.method === 'PATCH');
    expect(req.request.body).toEqual({ bill_reminders: true });
    req.flush({ id: 1, email: 'a@b.com', currency: 'QAR', bill_reminders: true });
    expect(auth.user()?.bill_reminders).toBe(true);
  });
});
