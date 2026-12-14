import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { CategoryService } from './category.service';
import { CATEGORY_COLORS } from './charts';
import { CategoryInfo } from './models';

const LIST: CategoryInfo[] = [
  { id: null, name: 'Food', color: '#2e86de', icon: '🍔', builtin: true, hidden: false, expense_count: 3 },
  { id: 7, name: 'Kids school', color: '#aa3366', icon: '🎒', builtin: false, hidden: false, expense_count: 2 },
  { id: 8, name: 'Old gym', color: '#123456', icon: '🏋️', builtin: false, hidden: true, expense_count: 5 },
];

describe('CategoryService', () => {
  function setup() {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    return { service: TestBed.inject(CategoryService), backend: TestBed.inject(HttpTestingController) };
  }

  it('keeps the list in a signal; pickers leave hidden ones out, filters keep them', () => {
    const { service, backend } = setup();
    service.refresh().subscribe();
    backend.expectOne((r) => r.url.endsWith('/categories/mine')).flush(LIST);
    expect(service.names()).toEqual(['Food', 'Kids school']);
    expect(service.allNames()).toEqual(['Food', 'Kids school', 'Old gym']);
    backend.verify();
  });

  it('gives colours and icons, with sensible fallbacks', () => {
    const { service, backend } = setup();
    expect(service.colorOf('Bills')).toBe(CATEGORY_COLORS['Bills']); // before loading
    expect(service.colorOf('Unknown')).toBe('#8395a7');
    service.refresh().subscribe();
    backend.expectOne((r) => r.url.endsWith('/categories/mine')).flush(LIST);
    expect(service.colorOf('Kids school')).toBe('#aa3366');
    expect(service.iconOf('Kids school')).toBe('🎒');
    expect(service.iconOf('Unknown')).toBe('🏷️');
  });

  it('creates, updates and deletes (moving the expenses)', () => {
    const { service, backend } = setup();
    service.create({ name: 'Pets', color: '#00aa00', icon: '🐶' }).subscribe();
    const post = backend.expectOne((r) => r.url.endsWith('/categories/mine'));
    expect(post.request.method).toBe('POST');
    expect(post.request.body).toEqual({ name: 'Pets', color: '#00aa00', icon: '🐶' });
    post.flush({});

    service.update(7, { name: 'School', color: '#aa3366', icon: '🎒', hidden: true }).subscribe();
    const put = backend.expectOne((r) => r.url.endsWith('/categories/mine/7'));
    expect(put.request.method).toBe('PUT');
    expect(put.request.body.hidden).toBe(true);
    put.flush({});

    service.remove(7, 'Food').subscribe();
    const del = backend.expectOne((r) => r.url.endsWith('/categories/mine/7'));
    expect(del.request.method).toBe('DELETE');
    expect(del.request.params.get('move_to')).toBe('Food');
    del.flush(null);
    backend.verify();
  });
});
