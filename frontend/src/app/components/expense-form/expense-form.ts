import { Component, computed, effect, inject, input, output } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';

import { AccountService } from '../../core/account.service';
import { Category, Expense, ExpenseInput } from '../../core/models';
import { parseTags } from '../../core/tag.service';

function today(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

/**
 * Add / edit form. It does NOT call the API itself:
 * it only emits the data, and the parent page decides what to do with it.
 */
@Component({
  selector: 'app-expense-form',
  imports: [ReactiveFormsModule],
  templateUrl: './expense-form.html',
  styleUrl: './expense-form.css',
})
export class ExpenseForm {
  readonly categories = input.required<Category[]>();
  readonly expense = input<Expense | null>(null); // set = edit mode, null = add mode
  readonly saving = input(false);
  /** Values to start a NEW expense with (e.g. read from a receipt photo). */
  readonly draft = input<Partial<ExpenseInput> | null>(null);

  /** The choices; an expense in a now-hidden category keeps its own category as a choice. */
  protected readonly options = computed(() => {
    const list = this.categories();
    const current = this.expense()?.category;
    return current && !list.includes(current) ? [...list, current] : list;
  });

  readonly saved = output<ExpenseInput>();
  protected readonly accounts = inject(AccountService);
  readonly cancelled = output<void>();

  protected readonly form = inject(FormBuilder).nonNullable.group({
    amount: [0, [Validators.required, Validators.min(0.01)]],
    category: ['Food' as Category, Validators.required],
    description: ['', [Validators.required, Validators.maxLength(100)]],
    spent_on: [today(), Validators.required],
    account_id: [null as number | null],
    tags: ['', Validators.maxLength(300)], // typed as text: "trip-india, work"
  });

  constructor() {
    this.accounts.ensureLoaded();
    // Whenever the parent gives us a different expense, fill (or reset) the form
    effect(() => {
      const expense = this.expense();
      if (expense) {
        this.form.setValue({
          amount: expense.amount,
          category: expense.category,
          description: expense.description,
          spent_on: expense.spent_on,
          account_id: expense.account_id,
          tags: expense.tags.join(', '),
        });
      } else {
        this.reset();
        const draft = this.draft();
        if (draft) {
          const { tags, ...rest } = draft; // e.g. what was read from a receipt
          this.form.patchValue({ ...rest, ...(tags ? { tags: tags.join(', ') } : {}) });
        }
      }
    });
  }

  submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    const { tags, ...rest } = this.form.getRawValue();
    this.saved.emit({ ...rest, tags: parseTags(tags) });
  }

  reset(): void {
    this.form.reset({ amount: 0, category: 'Food', description: '', spent_on: today(), account_id: null, tags: '' });
  }
}
