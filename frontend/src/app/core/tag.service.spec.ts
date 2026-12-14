import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { TagService, parseTags } from './tag.service';

describe('parseTags', () => {
  it('cleans what the user typed, like the server does', () => {
    expect(parseTags(' #Trip India, WORK ,, work, ##family ')).toEqual(['trip-india', 'work', 'family']);
    expect(parseTags('')).toEqual([]);
    expect(parseTags('رمضان')).toEqual(['رمضان']);
  });
});

describe('TagService', () => {
  function setup() {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    return { service: TestBed.inject(TagService), backend: TestBed.inject(HttpTestingController) };
  }

  it('lists tags, optionally between two dates', () => {
    const { service, backend } = setup();
    service.list('2026-12-01', '2026-12-31').subscribe();
    const request = backend.expectOne((r) => r.url.endsWith('/tags'));
    expect(request.request.params.get('date_from')).toBe('2026-12-01');
    expect(request.request.params.get('date_to')).toBe('2026-12-31');
    request.flush([]);
    backend.verify();
  });

  it('renames with PUT and removes with DELETE', () => {
    const { service, backend } = setup();
    service.rename('trip', 'holiday').subscribe();
    const put = backend.expectOne((r) => r.url.endsWith('/tags/trip'));
    expect(put.request.method).toBe('PUT');
    expect(put.request.body).toEqual({ name: 'holiday' });
    put.flush([]);
    service.remove('رمضان').subscribe();
    const del = backend.expectOne((r) => r.url.endsWith('/tags/' + encodeURIComponent('رمضان')));
    expect(del.request.method).toBe('DELETE');
    del.flush(null);
    backend.verify();
  });
});
