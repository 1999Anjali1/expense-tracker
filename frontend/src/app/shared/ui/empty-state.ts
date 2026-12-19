import { Component, input } from '@angular/core';
import { LucideDynamicIcon, LucideIconInput, LucideInbox } from '@lucide/angular';

/** <app-empty-state heading="No expenses yet">Add your first one!</app-empty-state> */
@Component({
  selector: 'app-empty-state',
  imports: [LucideDynamicIcon],
  host: { class: 'flex flex-col items-center gap-2 px-4 py-10 text-center' },
  template: `
    <span class="flex size-12 items-center justify-center rounded-full bg-soft text-muted">
      <svg [lucideIcon]="icon()" [size]="24" aria-hidden="true"></svg>
    </span>
    <p class="m-0 font-semibold text-ink">{{ heading() }}</p>
    <div class="text-sm text-muted"><ng-content /></div>
  `,
})
export class EmptyState {
  readonly heading = input.required<string>();
  readonly icon = input<LucideIconInput>(LucideInbox);
}
