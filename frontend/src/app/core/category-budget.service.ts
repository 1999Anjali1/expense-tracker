import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../environments/environment';
import { thisMonth } from './day.pipe';
import { Category, CategoryBudgetStatus } from './models';

/** All calls to the /api/category-budgets endpoints. */
@Injectable({ providedIn: 'root' })
export class CategoryBudgetService {
  private readonly http = inject(HttpClient);
  private readonly api = `${environment.apiUrl}/category-budgets`;

  /** One row per category for the given month ("2026-12"). */
  list(month: string): Observable<CategoryBudgetStatus[]> {
    return this.http.get<CategoryBudgetStatus[]>(this.api, { params: { month } });
  }

  /** Without `carryOver`, carrying unspent money over stays as it is. */
  set(category: Category, monthlyAmount: number, carryOver?: boolean): Observable<{ category: Category; monthly_amount: number }> {
    return this.http.put<{ category: Category; monthly_amount: number }>(
      `${this.api}/${encodeURIComponent(category)}`,
      { monthly_amount: monthlyAmount, month: thisMonth(), ...(carryOver !== undefined && { carry_over: carryOver }) },
    );
  }

  remove(category: Category): Observable<void> {
    return this.http.delete<void>(`${this.api}/${encodeURIComponent(category)}`);
  }
}
