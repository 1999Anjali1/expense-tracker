import { Injectable, computed, signal } from '@angular/core';

import { AR } from './ar';

export type Lang = 'en' | 'ar';
const KEY = 'lang';

function savedLang(): Lang {
  try {
    return localStorage.getItem(KEY) === 'ar' ? 'ar' : 'en';
  } catch {
    return 'en';
  }
}

/**
 * English / Arabic, decided in the browser (kept on this device, like the theme).
 *
 * The English text itself is the key: t('Add expense') gives 'إضافة مصروف' in Arabic.
 * A text without an Arabic version simply stays English, so nothing ever breaks.
 * Arabic also turns the page right-to-left: <html dir="rtl" lang="ar">, and the styles use
 * "start/end" instead of "left/right", so the whole layout mirrors by itself.
 */
@Injectable({ providedIn: 'root' })
export class I18nService {
  readonly lang = signal<Lang>(savedLang());
  readonly rtl = computed(() => this.lang() === 'ar');
  /** For dates and month names: Arabic names, but the usual 0-9 digits (as on Qatari bills). */
  readonly locale = computed(() => (this.lang() === 'ar' ? 'ar-QA-u-nu-latn' : 'en-GB'));

  /** Between two names, "from → to": it must point the way the page is read. */
  readonly arrow = computed(() => (this.rtl() ? '←' : '→'));

  constructor() {
    this.apply();
  }

  set(lang: Lang): void {
    this.lang.set(lang);
    try {
      localStorage.setItem(KEY, lang);
    } catch {
      // storage blocked: the choice still works until the page is reloaded
    }
    this.apply();
  }

  toggle(): void {
    this.set(this.lang() === 'ar' ? 'en' : 'ar');
  }

  /** Translate; {name} placeholders are filled from `params`. */
  t(text: string, params?: Record<string, string | number | null | undefined>): string {
    let result = this.lang() === 'ar' ? (AR[text] ?? text) : text;
    if (params) {
      for (const [key, value] of Object.entries(params)) {
        result = result.replaceAll(`{${key}}`, String(value ?? ''));
      }
    }
    return result;
  }

  private apply(): void {
    const html = document.documentElement;
    html.lang = this.lang();
    html.dir = this.rtl() ? 'rtl' : 'ltr';
  }
}
