import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../environments/environment';
import { Household, Invite, InvitePreview, Settlement, SharedExpense, SharedExpenseInput } from './models';

/** All calls to /api/household. */
@Injectable({ providedIn: 'root' })
export class HouseholdService {
  private readonly http = inject(HttpClient);
  private readonly api = `${environment.apiUrl}/household`;

  /** null = the user is not in a household yet. */
  get(): Observable<Household | null> {
    return this.http.get<Household | null>(this.api);
  }

  create(name: string): Observable<Household> {
    return this.http.post<Household>(this.api, { name });
  }

  rename(name: string): Observable<Household> {
    return this.http.put<Household>(this.api, { name });
  }

  delete(): Observable<void> {
    return this.http.delete<void>(this.api);
  }

  leave(): Observable<void> {
    return this.http.post<void>(`${this.api}/leave`, {});
  }

  removeMember(userId: number): Observable<void> {
    return this.http.delete<void>(`${this.api}/members/${userId}`);
  }

  makeOwner(userId: number): Observable<void> {
    return this.http.post<void>(`${this.api}/members/${userId}/make-owner`, {});
  }

  invite(email: string): Observable<Invite> {
    return this.http.post<Invite>(`${this.api}/invites`, { email });
  }

  cancelInvite(id: number): Observable<void> {
    return this.http.delete<void>(`${this.api}/invites/${id}`);
  }

  preview(token: string): Observable<InvitePreview> {
    return this.http.get<InvitePreview>(`${this.api}/invites/preview`, { params: { token } });
  }

  join(token: string): Observable<Household> {
    return this.http.post<Household>(`${this.api}/join`, { token });
  }

  expenses(month: string): Observable<SharedExpense[]> {
    return this.http.get<SharedExpense[]>(`${this.api}/expenses`, { params: { month } });
  }

  addExpense(data: SharedExpenseInput): Observable<SharedExpense> {
    return this.http.post<SharedExpense>(`${this.api}/expenses`, data);
  }

  deleteExpense(id: number): Observable<void> {
    return this.http.delete<void>(`${this.api}/expenses/${id}`);
  }

  settlements(): Observable<Settlement[]> {
    return this.http.get<Settlement[]>(`${this.api}/settlements`);
  }

  pay(toUserId: number, amount: number): Observable<Settlement> {
    return this.http.post<Settlement>(`${this.api}/settlements`, { to_user_id: toUserId, amount });
  }

  deleteSettlement(id: number): Observable<void> {
    return this.http.delete<void>(`${this.api}/settlements/${id}`);
  }
}
