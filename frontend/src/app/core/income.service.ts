import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../environments/environment';
import { Income, IncomeInput, IncomeSource } from './models';

/** All calls to the /api/income endpoints. */
@Injectable({ providedIn: 'root' })
export class IncomeService {
  private readonly http = inject(HttpClient);
  private readonly api = `${environment.apiUrl}/income`;

  list(month: string): Observable<Income[]> {
    return this.http.get<Income[]>(this.api, { params: { month } });
  }

  sources(): Observable<IncomeSource[]> {
    return this.http.get<IncomeSource[]>(`${this.api}/sources`);
  }

  create(data: IncomeInput): Observable<Income> {
    return this.http.post<Income>(this.api, data);
  }

  update(id: number, data: IncomeInput): Observable<Income> {
    return this.http.put<Income>(`${this.api}/${id}`, data);
  }

  delete(id: number): Observable<void> {
    return this.http.delete<void>(`${this.api}/${id}`);
  }
}
