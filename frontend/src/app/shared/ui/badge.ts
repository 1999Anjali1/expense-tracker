import { Component, computed, input } from '@angular/core';

export type BadgeTone = 'neutral' | 'accent' | 'ok' | 'warn' | 'bad' | 'tag';

const TONES: Record<BadgeTone, string> = {
  neutral: 'bg-soft text-ink-2',
  accent: 'bg-light text-accent',
  ok: 'bg-ok-soft text-ok-ink',
  warn: 'bg-warn-soft text-warn-ink',
  bad: 'bg-bad-soft text-bad',
  tag: 'bg-tag-soft text-tag-ink',
};

/**
 * <app-badge tone="bad">Over budget</app-badge>
 * <app-badge [color]="'#e67e22'" dot>Food</app-badge>   (a category, in its own colour)
 */
@Component({
  selector: 'app-badge',
  host: {
    '[class]': 'classes()',
    '[style.background-color]': "color() ? 'color-mix(in srgb, ' + color() + ' 16%, transparent)' : null",
    '[style.color]': "color() ? 'color-mix(in srgb, ' + color() + ' 75%, var(--text))' : null",
  },
  template: `
    @if (dot()) {
      <span class="size-2 shrink-0 rounded-full" [style.background-color]="color() || 'currentColor'"></span>
    }
    <ng-content />
  `,
})
export class Badge {
  readonly tone = input<BadgeTone>('neutral');
  /** Any CSS colour, e.g. a category colour: soft background + readable text of that colour. */
  readonly color = input('');
  readonly dot = input(false, { transform: (value: boolean | '') => value !== false });

  protected readonly classes = computed(
    () =>
      // plaintext: '#trip-india' keeps its order on an Arabic page
      'inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-semibold ' +
      '[unicode-bidi:plaintext] ' +
      (this.color() ? '' : TONES[this.tone()]),
  );
}
