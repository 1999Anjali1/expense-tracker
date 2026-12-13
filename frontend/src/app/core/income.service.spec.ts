import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { IncomeService } from './income.service';

describe('IncomeService', () => {
  it('lists income for one month and creates income with POST', () => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const service = TestBed.inject(IncomeService);
    const backend = TestBed.inject(HttpTestingController);

    service.list('2026-12').subscribe();
    const list = backend.expectOne((r) => r.url.endsWith('/income'));
    expect(list.request.params.get('month')).toBe('2026-12');
    list.flush([]);

    const data = { amount: 4500, source: 'Salary' as const, description: '', received_on: '2026-12-01', account_id: null };
    service.create(data).subscribe();
    const create = backend.expectOne((r) => r.url.endsWith('/income') && r.method === 'POST');
    expect(create.request.body).toEqual(data);
    create.flush({ id: 1, ...data });
    backend.verify();
  });
});
