import { Component, ElementRef, effect, inject, viewChild } from '@angular/core';

import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { ButtonDirective } from './button';
import { ConfirmService } from './confirm.service';

/**
 * Shows the question from ConfirmService. Uses the native <dialog> element: it traps the
 * keyboard focus inside, closes with Esc, and screen readers announce it as a dialog.
 * The browser always closes the dialog itself (a button calls close(), Esc closes it), and the
 * answer is given from its "close" event, so the dialog can never stay open by mistake.
 */
@Component({
  selector: 'app-confirm-dialog',
  imports: [ButtonDirective, TranslatePipe],
  template: `
    <dialog
      #dialog
      class="m-auto w-[min(92vw,420px)] rounded-2xl border border-line bg-surface p-6 text-ink shadow-2xl
             backdrop:bg-black/50"
      [attr.aria-labelledby]="'confirm-title'"
      (close)="closed()"
    >
      @if (confirm.current(); as question) {
        <div class="flex items-start gap-3">
          @if (question.danger) {
            <span class="flex size-10 shrink-0 items-center justify-center rounded-full bg-bad-soft text-bad">
              <!-- Drawn inline: this dialog loads with the app, before any icon library -->
              <svg viewBox="0 0 24 24" aria-hidden="true" class="size-5 fill-none stroke-current stroke-2 [stroke-linecap:round] [stroke-linejoin:round]">
                <path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3M12 9v4M12 17h.01"/>
              </svg>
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
          <button appButton variant="secondary" type="button" (click)="choose(false)">
            {{ question.cancelText || ('Cancel' | t) }}
          </button>
          <button appButton type="button" [variant]="question.danger ? 'danger' : 'primary'"
                  (click)="choose(true)" autofocus>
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
  private choice = false;

  constructor() {
    effect(() => {
      const element = this.dialog().nativeElement;
      if (this.confirm.current() && !element.open) element.showModal();
    });
  }

  protected choose(answer: boolean): void {
    this.choice = answer;
    this.dialog().nativeElement.close(); // -> "close" event -> closed()
  }

  /** The dialog closed: by a button (its choice) or by Esc (no). */
  protected closed(): void {
    const answer = this.choice;
    this.choice = false;
    this.confirm.answer(answer);
  }
}
