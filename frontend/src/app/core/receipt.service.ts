import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../environments/environment';
import { ReceiptInfo, ReceiptScan, StorageUse } from './models';

/**
 * Receipt photos / PDFs of expenses.
 * The file is downloaded with HttpClient (so the login token is sent) as a Blob, and shown
 * through a temporary blob: URL. A plain <img src="/api/..."> could not send the token.
 */
@Injectable({ providedIn: 'root' })
export class ReceiptService {
  private readonly http = inject(HttpClient);
  private readonly api = environment.apiUrl;

  upload(expenseId: number, file: File): Observable<ReceiptInfo> {
    const form = new FormData();
    form.append('file', file);
    return this.http.put<ReceiptInfo>(`${this.api}/expenses/${expenseId}/receipt`, form);
  }

  download(expenseId: number): Observable<Blob> {
    return this.http.get(`${this.api}/expenses/${expenseId}/receipt`, { responseType: 'blob' });
  }

  remove(expenseId: number): Observable<void> {
    return this.http.delete<void>(`${this.api}/expenses/${expenseId}/receipt`);
  }

  /** Read the shop, total and date from a receipt (nothing is saved). */
  read(file: File): Observable<ReceiptScan> {
    const form = new FormData();
    form.append('file', file);
    return this.http.post<ReceiptScan>(`${this.api}/receipts/read`, form);
  }

  usage(): Observable<StorageUse> {
    return this.http.get<StorageUse>(`${this.api}/receipts/usage`);
  }
}
