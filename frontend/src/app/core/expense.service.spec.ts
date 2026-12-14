import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { ExpenseService } from './expense.service';

describe('ExpenseService.search', () => {
  it('sends only the filters that are filled in', () => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const service = TestBed.inject(ExpenseService);
    const backend = TestBed.inject(HttpTestingController);

    service
      .search({ q: 'lulu', category: '', date_from: '', date_to: '2026-12-31', account_id: '',
        tag: 'trip-india', sort: '-amount', page: 2, page_size: 10 })
      .subscribe();

    const request = backend.expectOne((r) => r.url.endsWith('/expenses/search'));
    const params = request.request.params;
    expect(params.get('q')).toBe('lulu');
    expect(params.get('date_to')).toBe('2026-12-31');
    expect(params.get('sort')).toBe('-amount');
    expect(params.get('tag')).toBe('trip-india');
    expect(params.get('page')).toBe('2');
    expect(params.has('category')).toBe(false); // empty -> not sent
    expect(params.has('date_from')).toBe(false);
    request.flush({ items: [], total: 0, page: 2, page_size: 10, pages: 1 });
    backend.verify();
  });

  it('saves, reads, replaces and deletes a split receipt', () => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    const service = TestBed.inject(ExpenseService);
    const backend = TestBed.inject(HttpTestingController);
    const data = { description: 'Lulu', spent_on: '2026-12-05', account_id: null, tags: [],
      parts: [{ category: 'Food', amount: 300 }, { category: 'Shopping', amount: 200 }] };
    const id = 'a'.repeat(32);

    service.createSplit(data).subscribe();
    const post = backend.expectOne((r) => r.url.endsWith('/expenses/splits'));
    expect(post.request.method).toBe('POST');
    expect(post.request.body.parts.length).toBe(2);
    post.flush({});
    service.getSplit(id).subscribe();
    backend.expectOne((r) => r.url.endsWith(`/expenses/splits/${id}`) && r.method === 'GET').flush({});
    service.updateSplit(id, data).subscribe();
    backend.expectOne((r) => r.url.endsWith(`/expenses/splits/${id}`) && r.method === 'PUT').flush({});
    service.deleteSplit(id).subscribe();
    backend.expectOne((r) => r.url.endsWith(`/expenses/splits/${id}`) && r.method === 'DELETE').flush(null);
    backend.verify();
  });
});
