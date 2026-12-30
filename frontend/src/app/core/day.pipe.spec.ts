import { TestBed } from '@angular/core/testing';

import { DayPipe } from './day.pipe';
import { I18nService } from './i18n/i18n.service';

describe('DayPipe', () => {
  it('shows days and months as people read them, in the chosen language', () => {
    const pipe = TestBed.runInInjectionContext(() => new DayPipe());
    expect(pipe.transform('2026-12-03')).toBe('3 Dec 2026');
    expect(pipe.transform('2026-12')).toBe('December 2026');
    expect(pipe.transform(null)).toBe('');
    TestBed.inject(I18nService).set('ar');
    expect(pipe.transform('2026-12-03')).toContain('ديسمبر');
    TestBed.inject(I18nService).set('en');
  });
});
