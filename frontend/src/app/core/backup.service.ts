import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../environments/environment';
import { RestoreResult } from './models';

/** Full backup: all your data as one JSON file, and restoring it. */
@Injectable({ providedIn: 'root' })
export class BackupService {
  private readonly http = inject(HttpClient);
  private readonly api = `${environment.apiUrl}/backup`;

  /** The backup file as a Blob (through HttpClient, so the login token is sent). */
  download(): Observable<Blob> {
    return this.http.get(this.api, { responseType: 'blob' });
  }

  /** REPLACE all your data with the file. The password confirms it is really you. */
  restore(file: File, password: string): Observable<RestoreResult> {
    const form = new FormData();
    form.append('file', file);
    form.append('password', password);
    return this.http.post<RestoreResult>(`${this.api}/restore`, form);
  }
}
