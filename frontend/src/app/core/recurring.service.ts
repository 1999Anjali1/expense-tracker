import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../environments/environment';
import { Recurring, RecurringInput, SubscriptionSuggestion } from './models';

/** All calls to the /api/recurring endpoints. */
@Injectable({ providedIn: 'root' })
export class RecurringService {
  private readonly http = inject(HttpClient);
  private readonly api = `${environment.apiUrl}/recurring`;

  list(): Observable<Recurring[]> {
    return this.http.get<Recurring[]>(this.api);
  }

  create(data: RecurringInput): Observable<Recurring> {
    return this.http.post<Recurring>(this.api, data);
  }

  /** PUT sends every field, including active (false = paused). */
  update(id: number, data: RecurringInput): Observable<Recurring> {
    return this.http.put<Recurring>(`${this.api}/${id}`, data);
  }

  delete(id: number): Observable<void> {
    return this.http.delete<void>(`${this.api}/${id}`);
  }

  /** Payments that came back every month (the subscription finder). */
  suggestions(): Observable<SubscriptionSuggestion[]> {
    return this.http.get<SubscriptionSuggestion[]>(`${this.api}/suggestions`);
  }

  /** Make a suggestion a recurring expense (starting at the next payment). */
  acceptSuggestion(key: string): Observable<Recurring> {
    return this.http.post<Recurring>(`${this.api}/suggestions/${key}/accept`, {});
  }

  /** "Not a subscription": don't suggest it again. */
  dismissSuggestion(key: string): Observable<void> {
    return this.http.post<void>(`${this.api}/suggestions/${key}/dismiss`, {});
  }

  /** Add any due expenses now and return how many were created. */
  runNow(): Observable<{ created: number }> {
    return this.http.post<{ created: number }>(`${this.api}/run`, {});
  }
}

/** 1 -> "1st", 2 -> "2nd", 23 -> "23rd", 11 -> "11th" */
export function ordinal(day: number): string {
  const teen = day % 100 >= 11 && day % 100 <= 13;
  const suffix = teen ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' } as Record<number, string>)[day % 10] ?? 'th';
  return `${day}${suffix}`;
}
