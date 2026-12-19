import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../environments/environment';
import { Loan, LoanInput, LoanPlan } from './models';

/** All calls to the /api/loans endpoints. */
@Injectable({ providedIn: 'root' })
export class LoanService {
  private readonly http = inject(HttpClient);
  private readonly api = `${environment.apiUrl}/loans`;

  list(): Observable<Loan[]> {
    return this.http.get<Loan[]>(this.api);
  }

  create(data: LoanInput): Observable<Loan> {
    return this.http.post<Loan>(this.api, data);
  }

  update(id: number, data: LoanInput): Observable<Loan> {
    return this.http.put<Loan>(`${this.api}/${id}`, data);
  }

  delete(id: number): Observable<void> {
    return this.http.delete<void>(`${this.api}/${id}`);
  }

  /** Compare paying only the minimums with putting `extra` money a month on the loans. */
  plan(extra: number): Observable<LoanPlan> {
    return this.http.get<LoanPlan>(`${this.api}/plan`, { params: { extra } });
  }
}
