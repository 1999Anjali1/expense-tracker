import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../environments/environment';
import { Category, ColumnMapping, ImportPreview } from './models';

export interface ImportItem {
  spent_on: string;
  amount: number;
  description: string;
  category: Category;
  account_id: number | null;
}

/** Bank statement import: preview the file (nothing saved), then import chosen rows. */
@Injectable({ providedIn: 'root' })
export class ImportService {
  private readonly http = inject(HttpClient);
  private readonly api = `${environment.apiUrl}/import`;

  /** Sends the file as multipart form data. `mapping` overrides the guessed columns. */
  preview(file: File, mapping?: ColumnMapping): Observable<ImportPreview> {
    const form = new FormData();
    form.append('file', file);
    if (mapping) {
      form.append('mapping', JSON.stringify(mapping));
    }
    return this.http.post<ImportPreview>(`${this.api}/preview`, form);
  }

  commit(items: ImportItem[]): Observable<{ created: number }> {
    return this.http.post<{ created: number }>(`${this.api}/commit`, { items });
  }
}
