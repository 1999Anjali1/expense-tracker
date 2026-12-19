import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { LoanService } from './loan.service';

describe('LoanService', () => {
  it('adds, changes, deletes and asks for the plan with the extra money', () => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    const service = TestBed.inject(LoanService);
    const backend = TestBed.inject(HttpTestingController);
    const loan = { name: 'Car', balance: 40000, annual_rate: 6.5, monthly_payment: 1200 };

    service.create(loan).subscribe();
    expect(backend.expectOne((r) => r.url.endsWith('/loans') && r.method === 'POST').request.body).toEqual(loan);
    service.update(3, loan).subscribe();
    backend.expectOne((r) => r.url.endsWith('/loans/3') && r.method === 'PUT').flush({});
    service.delete(3).subscribe();
    backend.expectOne((r) => r.url.endsWith('/loans/3') && r.method === 'DELETE').flush(null);
    service.plan(500).subscribe();
    const plan = backend.expectOne((r) => r.url.endsWith('/loans/plan'));
    expect(plan.request.params.get('extra')).toBe('500');
  });
});
