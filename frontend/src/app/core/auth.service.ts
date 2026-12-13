import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, switchMap, tap } from 'rxjs';

import { environment } from '../../environments/environment';
import { Currency, TokenResponse, User } from './models';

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
  /** The currency to show amounts in. QAR until the user is loaded. */
  readonly currency = computed<Currency>(() => this.user()?.currency ?? 'QAR');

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

  currencies(): Observable<Currency[]> {
    return this.http.get<Currency[]>(`${this.api}/auth/currencies`);
  }

  /** Save the currency; every page updates at once because `user` is a signal. */
  setCurrency(currency: Currency): Observable<User> {
    return this.http
      .patch<User>(`${this.api}/auth/me`, { currency })
      .pipe(tap((user) => this.user.set(user)));
  }

  changePassword(currentPassword: string, newPassword: string): Observable<void> {
    return this.http.put<void>(`${this.api}/auth/me/password`, {
      current_password: currentPassword,
      new_password: newPassword,
    });
  }

  /** Delete the account and all its data on the server, then log out here. */
  deleteAccount(password: string): Observable<void> {
    return this.http
      .delete<void>(`${this.api}/auth/me`, { body: { password } })
      .pipe(tap(() => this.logout()));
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
