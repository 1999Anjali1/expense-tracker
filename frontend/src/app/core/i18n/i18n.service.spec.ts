import { TestBed } from '@angular/core/testing';

import { AR } from './ar';
import { I18nService } from './i18n.service';

describe('I18nService', () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.removeAttribute('dir');
  });
  afterEach(() => localStorage.clear());

  const create = () => TestBed.inject(I18nService);

  it('starts in English, left-to-right', () => {
    const i18n = create();
    expect(i18n.lang()).toBe('en');
    expect(i18n.t('Add expense')).toBe('Add expense');
    expect(document.documentElement.dir).toBe('ltr');
    expect(document.documentElement.lang).toBe('en');
  });

  it('switches to Arabic: Arabic texts, right-to-left page, choice remembered', () => {
    const i18n = create();
    i18n.set('ar');
    expect(i18n.t('Add expense')).toBe(AR['Add expense']);
    expect(document.documentElement.dir).toBe('rtl');
    expect(document.documentElement.lang).toBe('ar');
    expect(localStorage.getItem('lang')).toBe('ar');
  });

  it('remembers Arabic after a reload', () => {
    localStorage.setItem('lang', 'ar');
    expect(create().rtl()).toBe(true);
  });

  it('fills in {placeholders} in both languages', () => {
    const i18n = create();
    expect(i18n.t('Edit expense #{id}', { id: 7 })).toBe('Edit expense #7');
    i18n.set('ar');
    expect(i18n.t('Edit expense #{id}', { id: 7 })).toBe('تعديل المصروف رقم 7');
  });

  it('keeps English for a text without Arabic, so nothing breaks', () => {
    const i18n = create();
    i18n.set('ar');
    expect(i18n.t('A brand new text')).toBe('A brand new text');
  });

  it('toggle() goes back and forth', () => {
    const i18n = create();
    i18n.toggle();
    expect(i18n.lang()).toBe('ar');
    i18n.toggle();
    expect(i18n.lang()).toBe('en');
    expect(document.documentElement.dir).toBe('ltr');
  });

  it('every Arabic text keeps the same {placeholders} as its English key', () => {
    const names = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();
    for (const [english, arabic] of Object.entries(AR)) {
      expect(names(arabic), english).toEqual(names(english));
    }
  });
});
