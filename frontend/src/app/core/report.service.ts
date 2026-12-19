import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../environments/environment';
import { CalendarMonth, MonthComparison, YearReport } from './models';

/** All calls to the /api/reports endpoints used by the Reports page. */
@Injectable({ providedIn: 'root' })
export class ReportService {
  private readonly http = inject(HttpClient);
  private readonly api = `${environment.apiUrl}/reports`;

  year(year: number): Observable<YearReport> {
    return this.http.get<YearReport>(`${this.api}/year`, { params: { year } });
  }

  /** Every day of one month ("2026-12"): spent, income, and the bills to come. */
  calendar(month: string): Observable<CalendarMonth> {
    return this.http.get<CalendarMonth>(`${this.api}/calendar`, { params: { month } });
  }

  compare(month: string): Observable<MonthComparison> {
    return this.http.get<MonthComparison>(`${this.api}/compare`, { params: { month } });
  }

  /**
   * The CSV file as a Blob. It goes through HttpClient (not a plain link)
   * so the interceptor adds the login token.
   */
  exportCsv(dateFrom: string, dateTo: string): Observable<Blob> {
    return this.http.get(`${this.api}/expenses.csv`, {
      params: { date_from: dateFrom, date_to: dateTo },
      responseType: 'blob',
    });
  }
}

/** Save a Blob as a file: make a temporary link and click it. */
export function downloadBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

/** +12.5 -> "▲ 12.5%", -3 -> "▼ 3%", 0 -> "0%", null -> "new" */
export function changeLabel(percent: number | null): string {
  if (percent === null) return 'new';
  if (percent === 0) return '0%';
  return `${percent > 0 ? '▲' : '▼'} ${Math.abs(percent)}%`;
}
