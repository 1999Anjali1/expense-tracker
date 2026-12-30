import { Component, DestroyRef, effect, inject, input, output, signal, untracked } from '@angular/core';

import { errorMessage } from '../../core/api-error';
import { Expense } from '../../core/models';
import { MoneyPipe } from '../../core/money.pipe';
import { ReceiptService } from '../../core/receipt.service';
import { ConfirmService } from '../../shared/ui';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { I18nService } from '../../core/i18n/i18n.service';
import { DayPipe } from '../../core/day.pipe';

const MAX_BYTES = 5 * 1024 * 1024;

/**
 * Shows the receipt of one expense, and lets the user attach, replace, download or remove it.
 * The file is fetched as a Blob and shown through a temporary blob: URL, which is released
 * (URL.revokeObjectURL) when another receipt is shown or the viewer closes.
 */
@Component({
  selector: 'app-receipt-viewer',
  imports: [DayPipe, MoneyPipe, TranslatePipe],
  templateUrl: './receipt-viewer.html',
  styleUrl: './receipt-viewer.css',
})
export class ReceiptViewer {
  protected readonly i18n = inject(I18nService);
  private readonly confirm = inject(ConfirmService);
  readonly expense = input.required<Expense>();
  /** A receipt was added, replaced or removed (the page reloads its list). */
  readonly changed = output<void>();
  readonly closed = output<void>();

  private readonly api = inject(ReceiptService);
  protected readonly hasFile = signal(false);
  protected readonly url = signal<string | null>(null);
  protected readonly isPdf = signal(false);
  protected readonly busy = signal(false);
  protected readonly error = signal('');

  constructor() {
    effect(() => {
      const expense = this.expense();
      untracked(() => {
        this.hasFile.set(expense.has_receipt);
        this.load();
      });
    });
    inject(DestroyRef).onDestroy(() => this.release());
  }

  private load(): void {
    this.release();
    this.error.set('');
    if (!this.hasFile()) {
      return;
    }
    this.busy.set(true);
    this.api.download(this.expense().id).subscribe({
      next: (blob) => {
        this.isPdf.set(blob.type === 'application/pdf');
        this.url.set(URL.createObjectURL(blob));
        this.busy.set(false);
      },
      error: (err) => {
        this.error.set(errorMessage(err));
        this.busy.set(false);
      },
    });
  }

  private release(): void {
    const url = this.url();
    if (url) {
      URL.revokeObjectURL(url); // free the memory the file used
      this.url.set(null);
    }
  }

  onFile(event: Event): void {
    const picker = event.target as HTMLInputElement;
    const file = picker.files?.[0];
    picker.value = ''; // so choosing the same file again still works
    if (!file) {
      return;
    }
    if (file.size > MAX_BYTES) {
      this.error.set(this.i18n.t('The file is too big (the limit is 5 MB).'));
      return;
    }
    this.busy.set(true);
    this.error.set('');
    this.api.upload(this.expense().id, file).subscribe({
      next: () => {
        this.busy.set(false);
        this.hasFile.set(true);
        this.load();
        this.changed.emit();
      },
      error: (err) => {
        this.busy.set(false);
        this.error.set(errorMessage(err));
      },
    });
  }

  async remove(): Promise<void> {
    const yes = await this.confirm.ask({
      title: this.i18n.t('Remove this receipt? The expense stays.'),
      confirmText: this.i18n.t('Remove'),
      danger: true,
    });
    if (!yes) {
      return;
    }
    this.api.remove(this.expense().id).subscribe({
      next: () => {
        this.release();
        this.hasFile.set(false);
        this.changed.emit();
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }
}
