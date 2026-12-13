import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { ImportService } from './import.service';

describe('ImportService', () => {
  it('uploads the file as form data, with the chosen columns, then commits rows', () => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const service = TestBed.inject(ImportService);
    const backend = TestBed.inject(HttpTestingController);
    const file = new File(['Date,Description,Amount\n'], 'bank.csv', { type: 'text/csv' });
    const mapping = {
      date: 'Date', description: 'Description', amount: 'Amount', debit: null, credit: null,
      date_format: '%d/%m/%Y', sign: 'negative' as const,
    };

    service.preview(file, mapping).subscribe();
    const preview = backend.expectOne((r) => r.url.endsWith('/import/preview'));
    const body = preview.request.body as FormData;
    expect(body.get('file')).toBe(file);
    expect(JSON.parse(body.get('mapping') as string).date_format).toBe('%d/%m/%Y');
    preview.flush({});

    service.commit([{ spent_on: '2026-12-01', amount: 5, description: 'x', category: 'Food', account_id: null }]).subscribe();
    const commit = backend.expectOne((r) => r.url.endsWith('/import/commit'));
    expect(commit.request.body.items.length).toBe(1);
    commit.flush({ created: 1 });
    backend.verify();
  });
});
