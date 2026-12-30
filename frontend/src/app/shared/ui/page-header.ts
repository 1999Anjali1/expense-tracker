import { Component, input } from '@angular/core';

/**
 * The title at the top of every page, with one line of help and the page's own buttons:
 * <app-page-header heading="Income" text="What came in this month.">
 *   <button appButton>Add</button>
 * </app-page-header>
 */
@Component({
  selector: 'app-page-header',
  host: { class: 'mb-5 flex flex-wrap items-end justify-between gap-x-6 gap-y-3' },
  template: `
    <div class="min-w-0">
      <h2 class="m-0 text-[26px] leading-tight font-extrabold tracking-tight text-ink">{{ heading() }}</h2>
      @if (text()) {
        <p class="mt-1.5 mb-0 max-w-3xl text-sm leading-relaxed text-muted">{{ text() }}</p>
      }
    </div>
    <div class="flex flex-wrap items-center gap-2 empty:hidden"><ng-content /></div>
  `,
})
export class PageHeader {
  readonly heading = input.required<string>();
  readonly text = input('');
}
