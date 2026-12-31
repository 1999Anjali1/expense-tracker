import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { CategoryBudgetService } from './category-budget.service';
import { thisMonth } from './day.pipe';

describe('CategoryBudgetService', () => {
  it('lists one month, sets a limit with PUT and removes it with DELETE', () => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const service = TestBed.inject(CategoryBudgetService);
    const backend = TestBed.inject(HttpTestingController);

    service.list('2026-12').subscribe();
    const list = backend.expectOne((r) => r.url.endsWith('/category-budgets'));
    expect(list.request.params.get('month')).toBe('2026-12');
    list.flush([]);

    service.set('Food', 800).subscribe();
    const put = backend.expectOne((r) => r.url.endsWith('/category-budgets/Food'));
    expect(put.request.method).toBe('PUT');
    expect(put.request.body).toEqual({ monthly_amount: 800, month: thisMonth() }); // carrying over is left as it is
    put.flush({ category: 'Food', monthly_amount: 800 });

    service.set('Food', 800, false).subscribe();
    const off = backend.expectOne((r) => r.url.endsWith('/category-budgets/Food'));
    expect(off.request.body).toEqual({ monthly_amount: 800, month: thisMonth(), carry_over: false });
    off.flush({});

    service.remove('Food').subscribe();
    const del = backend.expectOne((r) => r.url.endsWith('/category-budgets/Food'));
    expect(del.request.method).toBe('DELETE');
    del.flush(null);
    backend.verify();
  });

  it('encodes category names with spaces in the address', () => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    const service = TestBed.inject(CategoryBudgetService);
    const backend = TestBed.inject(HttpTestingController);
    service.set('Kids school', 300).subscribe();
    backend.expectOne((r) => r.url.endsWith('/category-budgets/Kids%20school')).flush({});
    backend.verify();
  });
});
