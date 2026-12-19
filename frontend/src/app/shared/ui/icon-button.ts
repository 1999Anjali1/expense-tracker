import { Component, computed, input } from '@angular/core';
import { LucideDynamicIcon, LucideIconInput } from '@lucide/angular';

export type IconButtonTone = 'neutral' | 'accent' | 'danger';

const TONES: Record<IconButtonTone, string> = {
  neutral: 'hover:bg-soft hover:text-ink',
  accent: 'hover:bg-light hover:text-accent',
  danger: 'hover:bg-bad-soft hover:text-bad',
};

/**
 * An icon-only button: <button appIconButton [icon]="Pencil" label="Edit"></button>
 * The label is the button's accessible name (screen readers, tests) and its tooltip.
 */
@Component({
  selector: 'button[appIconButton]',
  imports: [LucideDynamicIcon],
  host: {
    '[attr.aria-label]': 'label()',
    '[attr.title]': 'label()',
    '[class]': 'classes()',
  },
  template: `<svg [lucideIcon]="icon()" [size]="size()" aria-hidden="true"></svg>`,
})
export class IconButton {
  readonly icon = input.required<LucideIconInput>();
  readonly label = input.required<string>();
  readonly tone = input<IconButtonTone>('neutral');
  readonly size = input(18);

  protected readonly classes = computed(
    () =>
      'inline-flex size-9 items-center justify-center rounded-lg border-0 bg-transparent p-0 text-muted ' +
      'cursor-pointer transition-colors focus-visible:outline-2 focus-visible:outline-accent ' +
      'disabled:cursor-not-allowed disabled:opacity-40 ' +
      TONES[this.tone()],
  );
}
