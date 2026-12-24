import { Component, inject } from '@angular/core';

import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { ToastService } from '../../core/toast.service';

/** Shows ToastService's message at the bottom (above the phone's tab bar). */
@Component({
  selector: 'app-toast',
  imports: [TranslatePipe],
  template: `
    <!-- Always in the page (empty when there is nothing), so screen readers announce new messages -->
    <div aria-live="polite" class="pointer-events-none fixed inset-x-4 bottom-28 z-40 mx-auto max-w-md md:bottom-6">
      @if (toasts.current(); as toast) {
        <div class="pointer-events-auto flex items-center gap-3 rounded-2xl bg-ink px-4 py-3 text-sm font-semibold text-page shadow-2xl">
          <span class="flex-1">{{ toast.text }}</span>
          @if (toast.undo) {
            <button type="button" (click)="toasts.undo()"
                    class="cursor-pointer rounded-lg border-0 bg-page px-3 py-1.5 font-extrabold text-ink">{{ 'Undo' | t }}</button>
          }
        </div>
      }
    </div>
  `,
})
export class ToastHost {
  protected readonly toasts = inject(ToastService);
}
