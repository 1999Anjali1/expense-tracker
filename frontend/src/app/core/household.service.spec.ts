import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { HouseholdService } from './household.service';

describe('HouseholdService', () => {
  it('adds a split expense, records a payment and joins with a token', () => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    const service = TestBed.inject(HouseholdService);
    const backend = TestBed.inject(HttpTestingController);

    const expense = {
      amount: 300, category: 'Food' as const, description: 'Groceries', spent_on: '2026-12-13',
      paid_by_id: 1, split_between: [1, 2],
    };
    service.addExpense(expense).subscribe();
    const add = backend.expectOne((r) => r.url.endsWith('/household/expenses'));
    expect(add.request.body.split_between).toEqual([1, 2]);
    add.flush({});

    service.pay(1, 150).subscribe();
    expect(backend.expectOne((r) => r.url.endsWith('/household/settlements')).request.body).toEqual({
      to_user_id: 1,
      amount: 150,
    });

    service.join('token-123').subscribe();
    expect(backend.expectOne((r) => r.url.endsWith('/household/join')).request.body).toEqual({ token: 'token-123' });
    backend.verify();
  });
});
