import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { ReportService, changeLabel } from './report.service';

describe('ReportService', () => {
  it('asks for a year, a comparison and a CSV file', () => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const service = TestBed.inject(ReportService);
    const backend = TestBed.inject(HttpTestingController);

    service.year(2026).subscribe();
    const year = backend.expectOne((r) => r.url.endsWith('/reports/year'));
    expect(year.request.params.get('year')).toBe('2026');
    year.flush({});

    service.compare('2026-12').subscribe();
    backend.expectOne((r) => r.url.endsWith('/reports/compare')).flush({});

    let size = 0;
    service.exportCsv('2026-12-01', '2026-12-31').subscribe((blob) => (size = blob.size));
    const csv = backend.expectOne((r) => r.url.endsWith('/reports/expenses.csv'));
    expect(csv.request.responseType).toBe('blob');
    expect(csv.request.params.get('date_from')).toBe('2026-12-01');
    csv.flush(new Blob(['Date,Category\n']));
    expect(size).toBeGreaterThan(0);
    backend.verify();
  });
});

describe('changeLabel', () => {
  it('shows an arrow up or down, or "new"', () => {
    expect(changeLabel(12.5)).toBe('▲ 12.5%');
    expect(changeLabel(-3)).toBe('▼ 3%');
    expect(changeLabel(0)).toBe('0%');
    expect(changeLabel(null)).toBe('new');
  });

  it('asks for the month calendar', () => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    const service = TestBed.inject(ReportService);
    const backend = TestBed.inject(HttpTestingController);
    service.calendar('2026-12').subscribe();
    const request = backend.expectOne((r) => r.url.endsWith('/reports/calendar'));
    expect(request.request.params.get('month')).toBe('2026-12');
    request.flush({});
    backend.verify();
  });
});
