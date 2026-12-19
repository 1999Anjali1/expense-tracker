import { Injectable, computed, effect, inject, signal, untracked } from '@angular/core';
import { Observable, catchError, concatMap, from, map, of, tap, throwError, toArray } from 'rxjs';

import { AuthService } from '../auth.service';
import { ExpenseService } from '../expense.service';
import { Expense, ExpenseInput } from '../models';
import { ConnectionService } from './connection.service';
import { isNetworkError } from './network';

/** An expense added without network, waiting on this device to be sent. */
export interface QueuedExpense {
  key: string; // local id, to remove it once sent
  data: ExpenseInput;
  added_at: string;
}

/** What one sync did. */
export interface SyncResult {
  sent: number;
  failed: string[]; // descriptions the server refused (e.g. invalid): not kept
}

/**
 * Expenses added while offline. They are kept in localStorage (per user, so another account
 * on this device never sends them) and sent one by one, in order, when the network is back.
 */
@Injectable({ providedIn: 'root' })
export class OfflineQueueService {
  private readonly auth = inject(AuthService);
  private readonly api = inject(ExpenseService);
  private readonly connection = inject(ConnectionService);

  readonly pending = signal<QueuedExpense[]>([]);
  readonly count = computed(() => this.pending().length);
  readonly syncing = signal(false);
  /** Goes up after each sync that sent something, so pages know to load their data again. */
  readonly syncedVersion = signal(0);
  readonly lastResult = signal<SyncResult | null>(null);

  private readonly storageKey = computed(() => {
    const id = this.auth.user()?.id;
    return id ? `offline-expenses:${id}` : null;
  });

  constructor() {
    effect(() => this.pending.set(this.read(this.storageKey())));
    // Network back: log in properly again, then send what is waiting
    effect(() => {
      if (this.connection.online() && this.auth.isLoggedIn()) {
        untracked(() => this.auth.reconnect().subscribe((ok) => ok && this.count() && this.sync().subscribe()));
      }
    });
  }

  /** Save to the server, or keep it on this device when there is no network (null = kept). */
  createOrKeep(data: ExpenseInput): Observable<Expense | null> {
    if (this.auth.offline() || !navigator.onLine) {
      this.keep(data);
      return of(null);
    }
    return this.api.create(data).pipe(
      catchError((error) => {
        if (!isNetworkError(error)) return throwError(() => error);
        this.keep(data);
        return of(null);
      }),
    );
  }

  /** Send everything waiting. Stops (and keeps the rest) if the network drops again. */
  sync(): Observable<SyncResult> {
    if (this.syncing() || !this.count() || this.auth.offline()) return of({ sent: 0, failed: [] });
    this.syncing.set(true);
    const result: SyncResult = { sent: 0, failed: [] };
    let networkGone = false;
    return from(this.pending()).pipe(
      concatMap((item) => {
        if (networkGone) return of(null);
        return this.api.create(item.data).pipe(
          tap(() => {
            result.sent++;
            this.remove(item.key);
          }),
          catchError((error) => {
            if (isNetworkError(error)) {
              networkGone = true; // try again next time
            } else {
              result.failed.push(item.data.description); // e.g. invalid: retrying will not help
              this.remove(item.key);
            }
            return of(null);
          }),
        );
      }),
      toArray(),
      map(() => result),
      tap(() => {
        this.syncing.set(false);
        if (result.sent || result.failed.length) {
          this.lastResult.set(result);
          this.syncedVersion.update((n) => n + 1);
        }
      }),
    );
  }

  private keep(data: ExpenseInput): void {
    const item: QueuedExpense = { key: crypto.randomUUID(), data, added_at: new Date().toISOString() };
    this.save([...this.pending(), item]);
  }

  private remove(key: string): void {
    this.save(this.pending().filter((item) => item.key !== key));
  }

  private save(items: QueuedExpense[]): void {
    this.pending.set(items);
    const key = this.storageKey();
    if (!key) return;
    try {
      if (items.length) localStorage.setItem(key, JSON.stringify(items));
      else localStorage.removeItem(key);
    } catch {
      // storage full or blocked: the items stay until the page is closed
    }
  }

  private read(key: string | null): QueuedExpense[] {
    if (!key) return [];
    try {
      return JSON.parse(localStorage.getItem(key) ?? '[]') as QueuedExpense[];
    } catch {
      return [];
    }
  }
}
