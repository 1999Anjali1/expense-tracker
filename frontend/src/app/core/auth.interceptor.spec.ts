import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { authInterceptor } from './auth.interceptor';
import { AuthService } from './auth.service';

@Component({ template: '' })
class EmptyPage {}

const UNAUTHORIZED = { status: 401, statusText: 'Unauthorized' };

describe('authInterceptor', () => {
  let http: HttpClient;
  let backend: HttpTestingController;
  let auth: AuthService;

  function setUp(token: string | null): void {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([{ path: 'login', component: EmptyPage }]), // logging out navigates here
        provideHttpClient(withInterceptors([authInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    backend = TestBed.inject(HttpTestingController);
    auth = TestBed.inject(AuthService);
    if (token) {
      auth.setToken(token);
    }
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

  it('refreshes the token on 401 and repeats the request', () => {
    setUp('old-token');
    let result: unknown;
    http.get('/api/summary').subscribe((body) => (result = body));

    backend.expectOne('/api/summary').flush(null, UNAUTHORIZED);
    backend.expectOne((r) => r.url.endsWith('/auth/refresh')).flush({ access_token: 'new-token' });
    const retry = backend.expectOne('/api/summary');
    expect(retry.request.headers.get('Authorization')).toBe('Bearer new-token');
    retry.flush({ total: 5 });

    expect(result).toEqual({ total: 5 });
    expect(auth.token()).toBe('new-token');
  });

  it('several 401s at once share ONE refresh call', () => {
    setUp('old-token');
    http.get('/api/a').subscribe();
    http.get('/api/b').subscribe();
    backend.expectOne('/api/a').flush(null, UNAUTHORIZED);
    backend.expectOne('/api/b').flush(null, UNAUTHORIZED);
    backend.expectOne((r) => r.url.endsWith('/auth/refresh')).flush({ access_token: 'new' }); // only one
    backend.expectOne('/api/a').flush({});
    backend.expectOne('/api/b').flush({});
  });

  it('logs out when the refresh also fails', () => {
    setUp('old-token');
    http.get('/api/summary').subscribe({ error: () => {} });
    backend.expectOne('/api/summary').flush(null, UNAUTHORIZED);
    backend.expectOne((r) => r.url.endsWith('/auth/refresh')).flush(null, UNAUTHORIZED);
    expect(auth.isLoggedIn()).toBe(false);
  });

  it('stays logged in when the refresh fails only because the network dropped', () => {
    setUp('old-token');
    http.get('/api/summary').subscribe({ error: () => {} });
    backend.expectOne('/api/summary').flush(null, UNAUTHORIZED);
    backend.expectOne((r) => r.url.endsWith('/auth/refresh')).flush(null, { status: 504, statusText: 'Gateway Timeout' });
    expect(auth.isLoggedIn()).toBe(true);
  });

  it('does not refresh when the login itself fails', () => {
    setUp(null);
    http.post('/api/auth/login', {}).subscribe({ error: () => {} });
    backend.expectOne('/api/auth/login').flush(null, UNAUTHORIZED);
    backend.expectNone((r) => r.url.endsWith('/auth/refresh'));
  });
});
