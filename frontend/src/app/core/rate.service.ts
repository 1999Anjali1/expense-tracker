import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

import { environment } from '../../environments/environment';
import { Currency, ExchangeRate } from './models';

/** Exchange rates (the server downloads them once a day and keeps them). */
@Injectable({ providedIn: 'root' })
export class RateService {
  private readonly http = inject(HttpClient);

  /** 1 `base` in your own currency on `day` ("2026-12-10"). */
  get(base: Currency, day: string): Observable<ExchangeRate> {
    return this.http.get<ExchangeRate>(`${environment.apiUrl}/rates`, { params: { base, day } });
  }
}
