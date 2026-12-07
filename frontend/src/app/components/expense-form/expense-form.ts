import { Component, effect, inject, input, output } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';

import { Category, Expense, ExpenseInput } from '../../core/models';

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

  readonly saved = output<ExpenseInput>();
  readonly cancelled = output<void>();

  protected readonly form = inject(FormBuilder).nonNullable.group({
    amount: [0, [Validators.required, Validators.min(0.01)]],
    category: ['Food' as Category, Validators.required],
    description: ['', [Validators.required, Validators.maxLength(100)]],
    spent_on: [today(), Validators.required],
  });

  constructor() {
    // Whenever the parent gives us a different expense, fill (or reset) the form
    effect(() => {
      const expense = this.expense();
      if (expense) {
        this.form.setValue({
          amount: expense.amount,
          category: expense.category,
          description: expense.description,
          spent_on: expense.spent_on,
        });
      } else {
        this.reset();
      }
    });
  }

  submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.saved.emit(this.form.getRawValue());
  }

  reset(): void {
    this.form.reset({ amount: 0, category: 'Food', description: '', spent_on: today() });
  }
}
