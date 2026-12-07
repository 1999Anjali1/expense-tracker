import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { authInterceptor } from './auth.interceptor';
import { AuthService } from './auth.service';

@Component({ template: '' })
class EmptyPage {}

describe('authInterceptor', () => {
  let http: HttpClient;
  let backend: HttpTestingController;

  function setUp(token: string | null): void {
    sessionStorage.clear();
    if (token) {
      sessionStorage.setItem('expense-tracker-token', token);
    }
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: 'login', component: EmptyPage }]), // logout() navigates here
        provideHttpClient(withInterceptors([authInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    backend = TestBed.inject(HttpTestingController);
  }

  afterEach(() => backend.verify());

  it('adds the Bearer token when logged in', () => {
    setUp('abc123');
    http.get('/api/expenses').subscribe();
    const request = backend.expectOne('/api/expenses');
    expect(request.request.headers.get('Authorization')).toBe('Bearer abc123');
    request.flush([]);
  });

  it('sends no Authorization header when logged out', () => {
    setUp(null);
    http.get('/api/categories').subscribe();
    const request = backend.expectOne('/api/categories');
    expect(request.request.headers.has('Authorization')).toBe(false);
    request.flush([]);
  });

  it('logs out when the server rejects the token (401)', () => {
    setUp('expired-token');
    const auth = TestBed.inject(AuthService);
    http.get('/api/summary').subscribe({ error: () => {} });
    backend.expectOne('/api/summary').flush(null, { status: 401, statusText: 'Unauthorized' });
    expect(auth.isLoggedIn()).toBe(false);
    expect(sessionStorage.getItem('expense-tracker-token')).toBeNull();
  });
});
