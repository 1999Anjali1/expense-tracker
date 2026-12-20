import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, computed, effect, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, catchError, finalize, map, of, retry, shareReplay, switchMap, tap, throwError, timer } from 'rxjs';

import { environment } from '../../environments/environment';
import { Currency, LoginResult, Session, TokenResponse, TwoFactorChallenge, TwoFactorSetup, User } from './models';
import { clearSavedData, isNetworkError, isSessionEnded } from './offline/network';

/** The logged-in user's profile (email, currency…: no password, no token), for opening the app offline. */
const PROFILE_KEY = 'offline-profile';

/**
 * Login state.
 *
 * - The ACCESS token (valid 15 minutes) is kept only in memory, never in localStorage or
 *   sessionStorage, so a malicious script cannot steal it from storage.
 * - The REFRESH token is an httpOnly cookie that only the server can read. When the access
 *   token runs out (or after a page reload) we call /auth/refresh to get a new one.
 * - OFFLINE: getting a token needs the server. If the app opens without network, the user
 *   stays logged in with the profile saved on this device and the data saved by the service
 *   worker. When the network is back, reconnect() gets a real token (or logs out if the
 *   session has ended meanwhile).
 */
@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);
  private readonly api = `${environment.apiUrl}/auth`;

  private readonly tokenSignal = signal<string | null>(null);
  private refreshInFlight: Observable<string> | null = null;

  readonly token = this.tokenSignal.asReadonly();
  readonly user = signal<User | null>(null);
  /** Logged in from the saved profile, without a token (no network when the app opened). */
  readonly offline = signal(false);
  readonly isLoggedIn = computed(() => this.tokenSignal() !== null || this.offline());
  /** The currency to show amounts in. QAR until the user is loaded. */
  readonly currency = computed<Currency>(() => this.user()?.currency ?? 'QAR');

  /**
   * Step 1: email + password. Either logs in straight away, or (with two-factor login on)
   * returns a short-lived challenge that loginWithCode() completes.
   */
  login(email: string, password: string): Observable<LoginResult> {
    // The login endpoint expects a form (OAuth2 standard), not JSON
    const body = new HttpParams().set('username', email).set('password', password);
    return this.http.post<TokenResponse | TwoFactorChallenge>(`${this.api}/login`, body).pipe(
      switchMap((response): Observable<LoginResult> => {
        if ('two_factor_required' in response) {
          return of({ twoFactor: true as const, challenge: response.challenge });
        }
        this.setToken(response.access_token);
        return this.loadUser().pipe(map((user) => ({ twoFactor: false as const, user })));
      }),
    );
  }

  /** Step 2 (only with two-factor login): the 6-digit code or a backup code. */
  loginWithCode(challenge: string, code: string): Observable<User> {
    return this.http.post<TokenResponse>(`${this.api}/login/2fa`, { challenge, code }).pipe(
      tap((response) => this.setToken(response.access_token)),
      switchMap(() => this.loadUser()),
    );
  }

  setUpTwoFactor(): Observable<TwoFactorSetup> {
    return this.http.post<TwoFactorSetup>(`${this.api}/2fa/setup`, {});
  }

  /** Confirms the app works; turns two-factor login on and returns the backup codes. */
  enableTwoFactor(code: string): Observable<string[]> {
    return this.http.post<{ backup_codes: string[] }>(`${this.api}/2fa/enable`, { code }).pipe(
      map((result) => result.backup_codes),
      switchMap((codes) => this.loadUser().pipe(map(() => codes))),
    );
  }

  newBackupCodes(code: string): Observable<string[]> {
    return this.http
      .post<{ backup_codes: string[] }>(`${this.api}/2fa/backup-codes`, { code })
      .pipe(map((result) => result.backup_codes));
  }

  backupCodesLeft(): Observable<number> {
    return this.http.get<number>(`${this.api}/2fa/backup-codes/left`);
  }

  disableTwoFactor(password: string, code: string): Observable<User> {
    return this.http
      .post<void>(`${this.api}/2fa/disable`, { password, code })
      .pipe(switchMap(() => this.loadUser()));
  }

  register(email: string, password: string): Observable<User> {
    return this.http.post<User>(`${this.api}/register`, { email, password });
  }

  loadUser(): Observable<User> {
    return this.http.get<User>(`${this.api}/me`).pipe(tap((user) => this.user.set(user)));
  }

  /**
   * Get a new access token using the refresh cookie. If several requests need it at the
   * same moment, they all share ONE call (the server would reject a second, rotated cookie).
   */
  refresh(): Observable<string> {
    if (!this.refreshInFlight) {
      this.refreshInFlight = this.http.post<TokenResponse>(`${this.api}/refresh`, {}).pipe(
        map((response) => response.access_token),
        tap((token) => this.setToken(token)),
        finalize(() => (this.refreshInFlight = null)),
        shareReplay(1),
      );
    }
    return this.refreshInFlight;
  }

  constructor() {
    // Keep the profile up to date on this device (it is removed again when logging out)
    effect(() => {
      const user = this.user();
      if (user) {
        try {
          localStorage.setItem(PROFILE_KEY, JSON.stringify(user));
        } catch {
          // storage blocked: the app just cannot open offline
        }
      }
    });
  }

  /** Runs once when the app starts: if the browser still has a session, log back in quietly. */
  restoreSession(): Observable<User | null> {
    return this.refresh().pipe(
      switchMap(() => this.loadUser()),
      catchError((error) => {
        const saved = isNetworkError(error) ? savedProfile() : null;
        if (saved) {
          // No network: open the app with what this device knows; reconnect() later
          this.user.set(saved);
          this.offline.set(true);
        }
        return of(saved); // else: no cookie or it expired: show the login page
      }),
    );
  }

  /**
   * Back online after opening the app offline: get a real token again. The first tries can
   * still fail while the network wakes up, so it retries a few times. It logs out ONLY when the
   * server says the session has ended; network trouble just keeps the offline mode.
   */
  reconnect(): Observable<boolean> {
    if (!this.offline()) return of(true);
    return this.refresh().pipe(
      retry({ count: 3, delay: (error, attempt) => (isNetworkError(error) ? timer(attempt * 1500) : throwError(() => error)) }),
      switchMap(() => this.loadUser()),
      tap(() => this.offline.set(false)),
      map(() => true),
      catchError((error) => {
        if (isSessionEnded(error)) this.endLocalSession(); // the session ended while offline
        return of(false);
      }),
    );
  }

  /** Log out this browser (the server forgets its refresh token). */
  logout(): void {
    this.http.post(`${this.api}/logout`, {}).subscribe({ error: () => {} });
    this.endLocalSession();
  }

  /** Log out every browser and device, this one included. */
  logoutEverywhere(): Observable<void> {
    return this.http.post<void>(`${this.api}/logout-all`, {}).pipe(tap(() => this.endLocalSession()));
  }

  sessions(): Observable<Session[]> {
    return this.http.get<Session[]>(`${this.api}/sessions`);
  }

  endSession(id: number): Observable<void> {
    return this.http.delete<void>(`${this.api}/sessions/${id}`);
  }

  currencies(): Observable<Currency[]> {
    return this.http.get<Currency[]>(`${this.api}/currencies`);
  }

  /** Save the currency; every page updates at once because `user` is a signal. */
  setCurrency(currency: Currency): Observable<User> {
    return this.http.patch<User>(`${this.api}/me`, { currency }).pipe(tap((user) => this.user.set(user)));
  }

  /** Turn the bill reminder emails on or off. */
  setBillReminders(on: boolean): Observable<User> {
    return this.http.patch<User>(`${this.api}/me`, { bill_reminders: on }).pipe(tap((user) => this.user.set(user)));
  }

  sendTestEmail(): Observable<{ detail: string }> {
    return this.http.post<{ detail: string }>(`${this.api}/me/test-email`, {});
  }

  /** Always succeeds (the server never says whether the email has an account). */
  forgotPassword(email: string): Observable<{ detail: string }> {
    return this.http.post<{ detail: string }>(`${this.api}/forgot-password`, { email });
  }

  resetPassword(token: string, newPassword: string): Observable<void> {
    return this.http.post<void>(`${this.api}/reset-password`, { token, new_password: newPassword });
  }

  /** Other devices are logged out; this one receives a fresh token. */
  changePassword(currentPassword: string, newPassword: string): Observable<void> {
    return this.http
      .put<TokenResponse>(`${this.api}/me/password`, {
        current_password: currentPassword,
        new_password: newPassword,
      })
      .pipe(
        tap((response) => this.setToken(response.access_token)),
        map(() => undefined),
      );
  }

  /** Delete the account and all its data on the server, then leave. */
  deleteAccount(password: string): Observable<void> {
    return this.http.delete<void>(`${this.api}/me`, { body: { password } }).pipe(tap(() => this.endLocalSession()));
  }

  setToken(token: string): void {
    this.tokenSignal.set(token);
    this.offline.set(false); // a real token: fully online again
  }

  /** Forget everything in this tab and go to the login page. */
  endLocalSession(): void {
    this.tokenSignal.set(null);
    this.user.set(null);
    this.offline.set(false);
    // Nothing of this user stays on the device for the next person
    try {
      localStorage.removeItem(PROFILE_KEY);
    } catch {
      // storage blocked: nothing was saved either
    }
    void clearSavedData();
    this.router.navigate(['/login']);
  }
}

function savedProfile(): User | null {
  try {
    const text = localStorage.getItem(PROFILE_KEY);
    return text ? (JSON.parse(text) as User) : null;
  } catch {
    return null;
  }
}
