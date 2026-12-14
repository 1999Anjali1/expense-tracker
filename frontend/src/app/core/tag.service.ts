import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../environments/environment';
import { TagSummary } from './models';

/** Turn what the user typed ("#Trip India, work") into tags (["trip-india", "work"]),
 *  the same way the server cleans them. */
export function parseTags(text: string): string[] {
  const tags = text
    .split(',')
    .map((part) => part.trim().replace(/^#+/, '').trim().toLowerCase().split(/\s+/).join('-'))
    .filter((tag) => tag.length > 0);
  return [...new Set(tags)];
}

/** All calls to the /api/tags endpoints. */
@Injectable({ providedIn: 'root' })
export class TagService {
  private readonly http = inject(HttpClient);
  private readonly api = `${environment.apiUrl}/tags`;

  /** Every tag in use, biggest total first. Dates ("2026-12-01") are optional. */
  list(dateFrom = '', dateTo = ''): Observable<TagSummary[]> {
    let params = new HttpParams();
    if (dateFrom) {
      params = params.set('date_from', dateFrom);
    }
    if (dateTo) {
      params = params.set('date_to', dateTo);
    }
    return this.http.get<TagSummary[]>(this.api, { params });
  }

  /** Rename on all expenses; renaming onto an existing tag merges the two. */
  rename(name: string, newName: string): Observable<TagSummary[]> {
    return this.http.put<TagSummary[]>(`${this.api}/${encodeURIComponent(name)}`, { name: newName });
  }

  /** Take the tag off every expense (the expenses stay). */
  remove(name: string): Observable<void> {
    return this.http.delete<void>(`${this.api}/${encodeURIComponent(name)}`);
  }
}
