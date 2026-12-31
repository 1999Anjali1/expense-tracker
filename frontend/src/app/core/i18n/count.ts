import { Pipe, PipeTransform, inject } from '@angular/core';

import { I18nService, Lang } from './i18n.service';

/** Arabic has five forms of a counted word: 1, 2, 3–10, 11–99, and the rest (0, 100 ...). */
interface Noun {
  en: [one: string, many: string];
  ar: { one: string; two: string; few: string; many: string; other: string };
}

const NOUNS = {
  expense: {
    en: ['expense', 'expenses'],
    ar: { one: 'مصروف واحد', two: 'مصروفان', few: '{n} مصاريف', many: '{n} مصروفاً', other: '{n} مصروف' },
  },
  goal: {
    en: ['goal', 'goals'],
    ar: { one: 'هدف واحد', two: 'هدفان', few: '{n} أهداف', many: '{n} هدفاً', other: '{n} هدف' },
  },
  month: {
    en: ['month', 'months'],
    ar: { one: 'شهر واحد', two: 'شهران', few: '{n} أشهر', many: '{n} شهراً', other: '{n} شهر' },
  },
  year: {
    en: ['year', 'years'],
    ar: { one: 'سنة واحدة', two: 'سنتان', few: '{n} سنوات', many: '{n} سنة', other: '{n} سنة' },
  },
} satisfies Record<string, Noun>;

export type CountedNoun = keyof typeof NOUNS;

/** 3, 'month' -> "3 months", or "3 أشهر" in Arabic. */
export function countText(n: number, noun: CountedNoun, lang: Lang = 'en'): string {
  const words: Noun = NOUNS[noun];
  if (lang === 'en') return `${n} ${words.en[n === 1 ? 0 : 1]}`;
  const form = new Intl.PluralRules('ar').select(n);
  return words.ar[form === 'zero' ? 'other' : form].replace('{n}', String(n));
}

/** {{ category.expense_count | count: 'expense' }} */
@Pipe({ name: 'count', pure: false })
export class CountPipe implements PipeTransform {
  private readonly i18n = inject(I18nService);

  transform(n: number, noun: CountedNoun): string {
    return countText(n, noun, this.i18n.lang());
  }
}
