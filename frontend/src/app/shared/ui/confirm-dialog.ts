import { Component, ElementRef, effect, inject, viewChild } from '@angular/core';
import { LucideTriangleAlert } from '@lucide/angular';

import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { ButtonDirective } from './button';
import { ConfirmService } from './confirm.service';

/**
 * Shows the question from ConfirmService. Uses the native <dialog> element: it traps the
 * keyboard focus inside, closes with Esc, and screen readers announce it as a dialog.
 */
@Component({
  selector: 'app-confirm-dialog',
  imports: [ButtonDirective, LucideTriangleAlert, TranslatePipe],
  template: `
    <dialog
      #dialog
      class="m-auto w-[min(92vw,420px)] rounded-2xl border border-line bg-surface p-6 text-ink shadow-2xl
             backdrop:bg-black/50"
      [attr.aria-labelledby]="'confirm-title'"
      (cancel)="$event.preventDefault(); confirm.answer(false)"
    >
      @if (confirm.current(); as question) {
        <div class="flex items-start gap-3">
          @if (question.danger) {
            <span class="flex size-10 shrink-0 items-center justify-center rounded-full bg-bad-soft text-bad">
              <svg lucideTriangleAlert [size]="20" aria-hidden="true"></svg>
            </span>
          }
          <div>
            <h2 id="confirm-title" class="m-0 text-lg font-bold">{{ question.title }}</h2>
            @if (question.message) {
              <p class="mt-2 mb-0 text-sm text-ink-2">{{ question.message }}</p>
            }
          </div>
        </div>
        <div class="mt-6 flex justify-end gap-2">
          <button appButton variant="secondary" type="button" (click)="confirm.answer(false)">
            {{ question.cancelText || ('Cancel' | t) }}
          </button>
          <button appButton type="button" [variant]="question.danger ? 'danger' : 'primary'"
                  (click)="confirm.answer(true)" autofocus>
            {{ question.confirmText || ((question.danger ? 'Delete' : 'Confirm') | t) }}
          </button>
        </div>
      }
    </dialog>
  `,
})
export class ConfirmDialog {
  protected readonly confirm = inject(ConfirmService);
  private readonly dialog = viewChild.required<ElementRef<HTMLDialogElement>>('dialog');

  constructor() {
    effect(() => {
      const element = this.dialog().nativeElement;
      if (this.confirm.current() && !element.open) element.showModal();
      if (!this.confirm.current() && element.open) element.close();
    });
  }
}
