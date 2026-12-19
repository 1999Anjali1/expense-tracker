import { Pipe, PipeTransform, inject } from '@angular/core';

import { I18nService } from './i18n.service';

/**
 * {{ 'Add expense' | t }}   {{ 'Edit expense #{id}' | t: { id: 7 } }}
 * Not "pure": it reads the language signal, so every text changes as soon as the language does.
 */
@Pipe({ name: 't', pure: false })
export class TranslatePipe implements PipeTransform {
  private readonly i18n = inject(I18nService);

  transform(text: string, params?: Record<string, string | number | null | undefined>): string {
    return this.i18n.t(text, params);
  }
}
