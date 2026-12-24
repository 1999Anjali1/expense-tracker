import { Injectable, inject } from '@angular/core';

import { errorMessage } from './api-error';
import { ExpenseService } from './expense.service';
import { I18nService } from './i18n/i18n.service';
import { Expense, ExpenseInput } from './models';
import { QuickAddService } from './quick-add.service';
import { ConfirmService } from '../shared/ui/confirm.service';
import { ToastService } from './toast.service';

/** What is needed to add the same expense again (for Undo). */
export function expenseToInput(expense: Expense): ExpenseInput {
  const { id: _id, split_id: _split, has_receipt: _receipt, source: _source, ...input } = expense;
  return input;
}

/**
 * Deleting one expense, the same way on every page:
 * - a normal expense goes at once, and the message at the bottom offers Undo (it is added again);
 * - one with a receipt asks first: Undo could not bring the receipt file back.
 * (Parts of a split receipt are handled by the Expenses page: the whole receipt goes.)
 */
@Injectable({ providedIn: 'root' })
export class ExpenseDeleteService {
  private readonly api = inject(ExpenseService);
  private readonly i18n = inject(I18nService);
  private readonly confirm = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly changes = inject(QuickAddService);

  /** Resolves true when the expense was deleted (the page then loads its list again). */
  async remove(expense: Expense): Promise<boolean> {
    const name = expense.description;
    if (expense.has_receipt) {
      const yes = await this.confirm.ask({
        title: this.i18n.t('Delete "{name}" and its receipt?', { name }),
        danger: true,
      });
      if (!yes) return false;
    }
    return new Promise((resolve) => {
      this.api.delete(expense.id).subscribe({
        next: () => {
          const undo = expense.has_receipt ? undefined : () => this.restore(expense);
          this.toasts.show(this.i18n.t('Deleted "{name}".', { name }), undo);
          resolve(true);
        },
        error: (err) => {
          this.toasts.show(errorMessage(err));
          resolve(false);
        },
      });
    });
  }

  private restore(expense: Expense): void {
    this.api.create(expenseToInput(expense)).subscribe({
      next: () => {
        this.toasts.show(this.i18n.t('"{name}" is back.', { name: expense.description }));
        this.changes.notifyChanged();
      },
      error: (err) => this.toasts.show(errorMessage(err)),
    });
  }
}
