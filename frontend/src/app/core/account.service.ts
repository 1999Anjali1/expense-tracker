import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Observable, tap } from 'rxjs';

import { environment } from '../../environments/environment';
import { Account, AccountInput, AccountsOverview, Transfer, TransferInput } from './models';

export const ACCOUNT_ICONS: Record<string, string> = {
  Cash: '💵',
  Bank: '🏦',
  'Credit card': '💳',
  Savings: '🐷',
};

/**
 * Accounts (wallets) and transfers.
 * The list is kept in a signal, so every form that offers an "Account" picker
 * shares one copy and updates as soon as an account is added or renamed.
 */
@Injectable({ providedIn: 'root' })
export class AccountService {
  private readonly http = inject(HttpClient);
  private readonly api = environment.apiUrl;
  private loaded = false;

  readonly overview = signal<AccountsOverview>({ accounts: [], net_worth: 0 });
  readonly accounts = computed(() => this.overview().accounts);

  /** Load once (forms call this); refresh() loads again after a change. */
  ensureLoaded(): void {
    if (!this.loaded) {
      this.loaded = true;
      this.refresh().subscribe({ error: () => (this.loaded = false) });
    }
  }

  refresh(): Observable<AccountsOverview> {
    return this.http.get<AccountsOverview>(`${this.api}/accounts`).pipe(tap((data) => this.overview.set(data)));
  }

  nameOf(id: number | null | undefined): string {
    return this.accounts().find((account) => account.id === id)?.name ?? '';
  }

  create(data: AccountInput): Observable<Account> {
    return this.http.post<Account>(`${this.api}/accounts`, data);
  }

  update(id: number, data: AccountInput): Observable<Account> {
    return this.http.put<Account>(`${this.api}/accounts/${id}`, data);
  }

  delete(id: number): Observable<void> {
    return this.http.delete<void>(`${this.api}/accounts/${id}`);
  }

  transfers(): Observable<Transfer[]> {
    return this.http.get<Transfer[]>(`${this.api}/transfers`);
  }

  transfer(data: TransferInput): Observable<Transfer> {
    return this.http.post<Transfer>(`${this.api}/transfers`, data);
  }

  deleteTransfer(id: number): Observable<void> {
    return this.http.delete<void>(`${this.api}/transfers/${id}`);
  }
}
