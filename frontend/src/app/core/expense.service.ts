import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../environments/environment';
import { thisMonth } from './day.pipe';
import {
  BuiltInCategory,
  Category,
  Expense,
  ExpenseInput,
  ExpensePage,
  SearchParams,
  SplitInput,
  SplitReceipt,
  Summary,
  TrendMonth,
} from './models';

/** All calls to the expense, budget and summary endpoints. */
@Injectable({ providedIn: 'root' })
export class ExpenseService {
  private readonly http = inject(HttpClient);
  private readonly api = environment.apiUrl;

  list(month: string, category?: Category | ''): Observable<Expense[]> {
    let params = new HttpParams().set('month', month);
    if (category) {
      params = params.set('category', category);
    }
    return this.http.get<Expense[]>(`${this.api}/expenses`, { params });
  }

  /** Search, filter, sort and page. Empty filters are not sent. */
  search(params: SearchParams): Observable<ExpensePage> {
    let httpParams = new HttpParams();
    for (const [key, value] of Object.entries(params)) {
      if (value !== '' && value !== null && value !== undefined) {
        httpParams = httpParams.set(key, String(value));
      }
    }
    return this.http.get<ExpensePage>(`${this.api}/expenses/search`, { params: httpParams });
  }

  create(data: ExpenseInput): Observable<Expense> {
    return this.http.post<Expense>(`${this.api}/expenses`, data);
  }

  update(id: number, data: ExpenseInput): Observable<Expense> {
    return this.http.put<Expense>(`${this.api}/expenses/${id}`, data);
  }

  delete(id: number): Observable<void> {
    return this.http.delete<void>(`${this.api}/expenses/${id}`);
  }

  // ----- One receipt split across categories -----
  createSplit(data: SplitInput): Observable<SplitReceipt> {
    return this.http.post<SplitReceipt>(`${this.api}/expenses/splits`, data);
  }

  getSplit(splitId: string): Observable<SplitReceipt> {
    return this.http.get<SplitReceipt>(`${this.api}/expenses/splits/${splitId}`);
  }

  updateSplit(splitId: string, data: SplitInput): Observable<SplitReceipt> {
    return this.http.put<SplitReceipt>(`${this.api}/expenses/splits/${splitId}`, data);
  }

  deleteSplit(splitId: string): Observable<void> {
    return this.http.delete<void>(`${this.api}/expenses/splits/${splitId}`);
  }

  summary(month: string): Observable<Summary> {
    return this.http.get<Summary>(`${this.api}/summary`, { params: { month } });
  }

  /** Spent and received per month for the last 12 months, ending with `end` ("2026-12"). */
  trend(end: string, months = 12): Observable<TrendMonth[]> {
    return this.http.get<TrendMonth[]>(`${this.api}/reports/trend`, {
      params: { end, months },
    });
  }

  /** The 6 built-in categories (public). Shared household expenses use only these. */
  builtInCategories(): Observable<BuiltInCategory[]> {
    return this.http.get<BuiltInCategory[]>(`${this.api}/categories`);
  }

  /** Without `carryOver`, carrying unspent money over stays as it is. */
  setBudget(monthlyAmount: number, carryOver?: boolean): Observable<{ monthly_amount: number }> {
    return this.http.put<{ monthly_amount: number }>(`${this.api}/budget`, {
      monthly_amount: monthlyAmount,
      month: thisMonth(),
      ...(carryOver !== undefined && { carry_over: carryOver }),
    });
  }
}
