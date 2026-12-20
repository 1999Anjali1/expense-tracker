import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../environments/environment';
import { SmsChange, SmsLinkCreated, SmsLinkStatus, SmsList, SmsMessage, SmsResult, SmsStatus } from './models';

/** All calls to the /api/sms endpoints (bank SMS -> expenses). */
@Injectable({ providedIn: 'root' })
export class SmsService {
  private readonly http = inject(HttpClient);
  private readonly api = `${environment.apiUrl}/sms`;

  linkStatus(): Observable<SmsLinkStatus> {
    return this.http.get<SmsLinkStatus>(`${this.api}/link`);
  }

  /** A new phone key (the old one stops working). Shown only once. */
  createLink(): Observable<SmsLinkCreated> {
    return this.http.post<SmsLinkCreated>(`${this.api}/link`, {});
  }

  deleteLink(): Observable<void> {
    return this.http.delete<void>(`${this.api}/link`);
  }

  /** Paste an SMS by hand: the same as the phone sending it. */
  paste(text: string): Observable<SmsResult> {
    return this.http.post<SmsResult>(`${this.api}/paste`, { text });
  }

  list(status: SmsStatus | null = null): Observable<SmsList> {
    const params: Record<string, string> = status ? { status } : {};
    return this.http.get<SmsList>(`${this.api}/messages`, { params });
  }

  /** Spam or wrong: removes the expense it made. */
  remove(id: number): Observable<SmsMessage> {
    return this.http.post<SmsMessage>(`${this.api}/messages/${id}/remove`, {});
  }

  /** Add one that was not added by itself (withdrawal, unclear, ignored, removed). */
  add(id: number, change: SmsChange = {}): Observable<SmsMessage> {
    return this.http.post<SmsMessage>(`${this.api}/messages/${id}/add`, change);
  }

  /** Change the reason (description) or category of the expense it made. */
  update(id: number, change: SmsChange): Observable<SmsMessage> {
    return this.http.put<SmsMessage>(`${this.api}/messages/${id}/expense`, change);
  }
}
