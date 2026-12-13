import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../environments/environment';
import { Contribution, Goal, GoalInput } from './models';

/** All calls to the /api/goals endpoints. */
@Injectable({ providedIn: 'root' })
export class GoalService {
  private readonly http = inject(HttpClient);
  private readonly api = `${environment.apiUrl}/goals`;

  list(): Observable<Goal[]> {
    return this.http.get<Goal[]>(this.api);
  }

  create(data: GoalInput): Observable<Goal> {
    return this.http.post<Goal>(this.api, data);
  }

  update(id: number, data: GoalInput): Observable<Goal> {
    return this.http.put<Goal>(`${this.api}/${id}`, data);
  }

  delete(id: number): Observable<void> {
    return this.http.delete<void>(`${this.api}/${id}`);
  }

  /** amount > 0 adds money, amount < 0 takes it out. Returns the updated goal. */
  contribute(id: number, amount: number): Observable<Goal> {
    return this.http.post<Goal>(`${this.api}/${id}/contributions`, { amount });
  }

  history(id: number): Observable<Contribution[]> {
    return this.http.get<Contribution[]>(`${this.api}/${id}/contributions`);
  }
}
