import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, switchMap, tap } from 'rxjs';

import { environment } from '../../environments/environment';
import { TokenResponse, User } from './models';

const TOKEN_KEY = 'expense-tracker-token';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);
  private readonly api = environment.apiUrl;

  // The JWT. Kept in sessionStorage so a page refresh keeps you logged in (until the tab closes).
  private readonly tokenSignal = signal<string | null>(sessionStorage.getItem(TOKEN_KEY));

  readonly token = this.tokenSignal.asReadonly();
  readonly isLoggedIn = computed(() => this.tokenSignal() !== null);
  readonly user = signal<User | null>(null);

  login(email: string, password: string): Observable<User> {
    // The login endpoint expects a form (OAuth2 standard), not JSON
    const body = new HttpParams().set('username', email).set('password', password);
    return this.http.post<TokenResponse>(`${this.api}/auth/login`, body).pipe(
      tap((response) => this.saveToken(response.access_token)),
      switchMap(() => this.loadUser()),
    );
  }

  register(email: string, password: string): Observable<User> {
    return this.http.post<User>(`${this.api}/auth/register`, { email, password });
  }

  loadUser(): Observable<User> {
    return this.http.get<User>(`${this.api}/auth/me`).pipe(tap((user) => this.user.set(user)));
  }

  logout(): void {
    sessionStorage.removeItem(TOKEN_KEY);
    this.tokenSignal.set(null);
    this.user.set(null);
    this.router.navigate(['/login']);
  }

  private saveToken(token: string): void {
    sessionStorage.setItem(TOKEN_KEY, token);
    this.tokenSignal.set(token);
  }
}
