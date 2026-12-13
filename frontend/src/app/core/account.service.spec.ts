import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { AccountService } from './account.service';

const OVERVIEW = {
  net_worth: 950,
  accounts: [
    { id: 1, name: 'QNB current', kind: 'Bank', opening_balance: 1000, money_in: 0, money_out: 50, balance: 950, transactions: 1 },
  ],
};

describe('AccountService', () => {
  function setup() {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    return { service: TestBed.inject(AccountService), backend: TestBed.inject(HttpTestingController) };
  }

  it('loads the accounts only once and keeps them in a signal', () => {
    const { service, backend } = setup();
    service.ensureLoaded();
    service.ensureLoaded();
    backend.expectOne((r) => r.url.endsWith('/accounts')).flush(OVERVIEW); // only one request
    expect(service.accounts().length).toBe(1);
    expect(service.nameOf(1)).toBe('QNB current');
    expect(service.nameOf(null)).toBe('');
    backend.verify();
  });

  it('sends a transfer', () => {
    const { service, backend } = setup();
    const data = { from_account_id: 1, to_account_id: 2, amount: 300, made_on: '2026-12-13', note: 'ATM' };
    service.transfer(data).subscribe();
    const req = backend.expectOne((r) => r.url.endsWith('/transfers'));
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual(data);
    req.flush({ id: 9, ...data });
  });
});
