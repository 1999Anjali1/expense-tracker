import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { RecurringService, ordinal } from './recurring.service';

describe('RecurringService', () => {
  it('creates with POST, pauses with PUT and runs the job with POST /run', () => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const service = TestBed.inject(RecurringService);
    const backend = TestBed.inject(HttpTestingController);
    const data = { amount: 3000, category: 'Bills' as const, description: 'Rent', spent_on: '2026-12-01', account_id: null };

    service.create(data).subscribe();
    const create = backend.expectOne((r) => r.url.endsWith('/recurring') && r.method === 'POST');
    expect(create.request.body).toEqual(data);
    create.flush({});

    service.update(7, { ...data, active: false }).subscribe();
    const update = backend.expectOne((r) => r.url.endsWith('/recurring/7'));
    expect(update.request.method).toBe('PUT');
    expect(update.request.body.active).toBe(false);
    update.flush({});

    service.runNow().subscribe((result) => expect(result.created).toBe(2));
    backend.expectOne((r) => r.url.endsWith('/recurring/run')).flush({ created: 2 });
    backend.verify();
  });
});

describe('ordinal', () => {
  it('adds st, nd, rd and th correctly', () => {
    expect([1, 2, 3, 4, 11, 12, 13, 21, 22, 23, 31].map(ordinal)).toEqual([
      '1st', '2nd', '3rd', '4th', '11th', '12th', '13th', '21st', '22nd', '23rd', '31st',
    ]);
  });

  it('lists, accepts and dismisses subscription suggestions', () => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    const service = TestBed.inject(RecurringService);
    const backend = TestBed.inject(HttpTestingController);
    service.suggestions().subscribe();
    backend.expectOne((r) => r.url.endsWith('/recurring/suggestions') && r.method === 'GET').flush([]);
    service.acceptSuggestion('0123456789abcdef').subscribe();
    backend.expectOne((r) => r.url.endsWith('/recurring/suggestions/0123456789abcdef/accept') && r.method === 'POST').flush({});
    service.dismissSuggestion('0123456789abcdef').subscribe();
    backend.expectOne((r) => r.url.endsWith('/recurring/suggestions/0123456789abcdef/dismiss') && r.method === 'POST').flush(null);
    backend.verify();
  });
});
