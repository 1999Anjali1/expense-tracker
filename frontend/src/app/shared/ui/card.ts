import { Component, input } from '@angular/core';

/**
 * <app-card heading="Expenses this month">
 *   <a card-actions routerLink="/expenses">See all</a>
 *   …content…
 * </app-card>
 */
@Component({
  selector: 'app-card',
  host: { class: 'block rounded-2xl border border-line bg-surface p-5 shadow-sm' },
  template: `
    @if (heading()) {
      <div class="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 class="m-0 text-base font-bold text-accent">{{ heading() }}</h2>
        <div class="flex items-center gap-2"><ng-content select="[card-actions]" /></div>
      </div>
    }
    <ng-content />
  `,
})
export class Card {
  readonly heading = input('');
}
