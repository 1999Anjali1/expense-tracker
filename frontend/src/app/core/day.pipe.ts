import { Pipe, PipeTransform, inject } from '@angular/core';

import { I18nService } from './i18n/i18n.service';

/**
 * {{ '2026-12-20' | day }} -> "20 Dec 2026", {{ '2026-12' | day }} -> "December 2026",
 * with Arabic month names when the app is in Arabic (so it is not "pure").
 */
@Pipe({ name: 'day', pure: false })
export class DayPipe implements PipeTransform {
  private readonly i18n = inject(I18nService);

  transform(value: string | null | undefined): string {
    if (!value) return '';
    const [year, month, day] = value.split('-').map(Number);
    return new Date(year, month - 1, day || 1).toLocaleDateString(
      this.i18n.locale(),
      day ? { day: 'numeric', month: 'short', year: 'numeric' } : { month: 'long', year: 'numeric' },
    );
  }
}
