import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { AuthService } from '../auth.service';
import { ExpenseInput } from '../models';
import { OfflineQueueService } from './offline-queue.service';

@Component({ template: '' })
class EmptyPage {}

const USER = { id: 7, email: 'a@b.com', currency: 'QAR' as const, bill_reminders: false, totp_enabled: false };
const NO_NETWORK = { status: 0, statusText: 'Unknown Error' };
const coffee: ExpenseInput = { amount: 12.5, category: 'Food', description: 'Coffee', spent_on: '2026-12-19' } as ExpenseInput;
const taxi: ExpenseInput = { amount: 30, category: 'Transport', description: 'Taxi', spent_on: '2026-12-19' } as ExpenseInput;

describe('OfflineQueueService', () => {
  beforeEach(() => localStorage.clear());
  afterEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  function setup() {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideRouter([{ path: 'login', component: EmptyPage }]),
      ],
    });
    const auth = TestBed.inject(AuthService);
    auth.setToken('tok');
    auth.user.set(USER);
    const queue = TestBed.inject(OfflineQueueService);
    TestBed.tick();
    return { auth, queue, backend: TestBed.inject(HttpTestingController) };
  }

  const expenses = (backend: HttpTestingController) =>
    backend.match((r) => r.method === 'POST' && r.url.endsWith('/expenses'));

  it('saves normally when online', () => {
    const { queue, backend } = setup();
    let result: unknown;
    queue.createOrKeep(coffee).subscribe((r) => (result = r));
    expenses(backend)[0].flush({ id: 1, ...coffee });
    expect(result).toEqual({ id: 1, ...coffee });
    expect(queue.count()).toBe(0);
  });

  it('keeps the expense on the device when the request cannot go out', () => {
    const { queue, backend } = setup();
    let result: unknown = 'not yet';
    queue.createOrKeep(coffee).subscribe((r) => (result = r));
    expenses(backend)[0].flush(null, NO_NETWORK);
    expect(result).toBeNull();
    expect(queue.pending().map((item) => item.data)).toEqual([coffee]);
    expect(JSON.parse(localStorage.getItem('offline-expenses:7')!)).toHaveLength(1);
  });

  it('does not even try when the browser knows it is offline', () => {
    vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(false);
    const { queue, backend } = setup();
    queue.createOrKeep(coffee).subscribe();
    expect(expenses(backend)).toHaveLength(0);
    expect(queue.count()).toBe(1);
  });

  it('a real error (e.g. invalid data) is shown, not kept', () => {
    const { queue, backend } = setup();
    let failed = false;
    queue.createOrKeep(coffee).subscribe({ error: () => (failed = true) });
    expenses(backend)[0].flush({ detail: 'Invalid' }, { status: 422, statusText: 'Unprocessable' });
    expect(failed).toBe(true);
    expect(queue.count()).toBe(0);
  });

  it('sends what is waiting, in order, and tells the pages to reload', () => {
    vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(false);
    const { queue, backend } = setup();
    queue.createOrKeep(coffee).subscribe();
    queue.createOrKeep(taxi).subscribe();
    vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(true);

    let result: unknown;
    queue.sync().subscribe((r) => (result = r));
    const first = expenses(backend);
    expect(first.map((r) => r.request.body.description)).toEqual(['Coffee']); // one at a time
    first[0].flush({ id: 1, ...coffee });
    expenses(backend)[0].flush({ id: 2, ...taxi });

    expect(result).toEqual({ sent: 2, failed: [] });
    expect(queue.count()).toBe(0);
    expect(localStorage.getItem('offline-expenses:7')).toBeNull();
    expect(queue.syncedVersion()).toBe(1);
  });

  it('stops and keeps the rest when the network drops again', () => {
    vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(false);
    const { queue, backend } = setup();
    queue.createOrKeep(coffee).subscribe();
    queue.createOrKeep(taxi).subscribe();
    vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(true);

    queue.sync().subscribe();
    expenses(backend)[0].flush(null, NO_NETWORK);
    expect(expenses(backend)).toHaveLength(0); // the taxi is not tried
    expect(queue.pending().map((item) => item.data.description)).toEqual(['Coffee', 'Taxi']);
  });

  it('drops an expense the server refuses, and reports it', () => {
    vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(false);
    const { queue, backend } = setup();
    queue.createOrKeep(coffee).subscribe();
    vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(true);

    let result: unknown;
    queue.sync().subscribe((r) => (result = r));
    expenses(backend)[0].flush({ detail: 'Invalid' }, { status: 422, statusText: 'Unprocessable' });
    expect(result).toEqual({ sent: 0, failed: ['Coffee'] });
    expect(queue.count()).toBe(0);
  });

  it('keeps each account separate on a shared device', () => {
    localStorage.setItem('offline-expenses:99', JSON.stringify([{ key: 'k', data: coffee, added_at: '' }]));
    const { queue } = setup(); // user 7
    expect(queue.count()).toBe(0);
  });
});
