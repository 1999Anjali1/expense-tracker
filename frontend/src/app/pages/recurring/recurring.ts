import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';

import { AccountService } from '../../core/account.service';
import { errorMessage } from '../../core/api-error';
import { CategoryService } from '../../core/category.service';
import { MoneyPipe } from '../../core/money.pipe';
import { ExpenseService } from '../../core/expense.service';
import { Category, Recurring, RecurringInput, SubscriptionSuggestion } from '../../core/models';
import { RecurringService, ordinal } from '../../core/recurring.service';
import { I18nService } from '../../core/i18n/i18n.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { PageHeader, ButtonDirective } from '../../shared/ui';
import { DayPipe } from '../../core/day.pipe';

function today(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

@Component({
  selector: 'app-recurring',
  imports: [TranslatePipe, DayPipe, PageHeader, ButtonDirective, MoneyPipe, ReactiveFormsModule],
  templateUrl: './recurring.html',
  styleUrl: './recurring.css',
})
export class RecurringPage implements OnInit {
  protected readonly i18n = inject(I18nService);
  private readonly day = new DayPipe();
  private readonly api = inject(RecurringService);
  protected readonly accounts = inject(AccountService);
  private readonly expenses = inject(ExpenseService);

  protected readonly cats = inject(CategoryService);
  protected readonly categories = this.cats.names;
  protected readonly items = signal<Recurring[]>([]);
  // The subscription finder: repeating payments that are not recurring yet
  protected readonly suggestions = signal<SubscriptionSuggestion[]>([]);
  protected readonly suggestedMonthly = computed(() => this.suggestions().reduce((sum, s) => sum + s.amount, 0));
  protected readonly editing = signal<Recurring | null>(null);
  protected readonly loading = signal(true);
  protected readonly saving = signal(false);
  protected readonly error = signal('');
  protected readonly message = signal('');

  /** What the active items cost every month. */
  protected readonly monthlyTotal = computed(() =>
    this.items()
      .filter((item) => item.active)
      .reduce((sum, item) => sum + item.amount, 0),
  );
  protected readonly activeCount = computed(() => this.items().filter((item) => item.active).length);

  protected readonly form = inject(FormBuilder).nonNullable.group({
    amount: [null as number | null, [Validators.required, Validators.min(0.01)]],
    category: ['Bills' as Category, Validators.required],
    description: ['', [Validators.required, Validators.maxLength(100)]],
    spent_on: [today(), Validators.required],
    account_id: [null as number | null],
  });

  ngOnInit(): void {
    this.accounts.ensureLoaded();
    this.cats.refresh().subscribe();
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.api.suggestions().subscribe({ next: (found) => this.suggestions.set(found), error: () => this.suggestions.set([]) });
    this.api.list().subscribe({
      next: (items) => {
        this.items.set(items);
        this.error.set('');
        this.loading.set(false);
      },
      error: (err) => {
        this.error.set(errorMessage(err));
        this.loading.set(false);
      },
    });
  }

  edit(item: Recurring): void {
    this.editing.set(item);
    this.message.set('');
    this.form.setValue({
      amount: item.amount,
      category: item.category,
      description: item.description,
      spent_on: item.next_due,
      account_id: item.account_id,
    });
  }

  cancelEdit(): void {
    this.editing.set(null);
    this.form.reset({ amount: null, category: 'Bills', description: '', spent_on: today(), account_id: null });
  }

  save(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    const editing = this.editing();
    const data = { ...this.form.getRawValue(), active: editing?.active ?? true } as RecurringInput;
    const request = editing ? this.api.update(editing.id, data) : this.api.create(data);
    this.saving.set(true);
    request.subscribe({
      next: (saved) => {
        const added = !editing && saved.next_due !== data.spent_on;
        this.message.set(
          this.i18n.t(
            editing
              ? 'Changes saved.'
              : added
                ? 'Added. The expenses that were already due (up to today) were created.'
                : 'Added. The first expense will be created on {date}.',
            { date: this.day.transform(saved.next_due) },
          ),
        );
        this.saving.set(false);
        this.cancelEdit();
        this.load();
      },
      error: (err) => {
        this.error.set(errorMessage(err));
        this.saving.set(false);
      },
    });
  }

  /** Pause stops new expenses; resume starts again from the next due date (no back-filling). */
  toggle(item: Recurring): void {
    const data: RecurringInput = {
      amount: item.amount,
      category: item.category,
      description: item.description,
      spent_on: item.next_due,
      active: !item.active,
      account_id: item.account_id,
    };
    this.api.update(item.id, data).subscribe({
      next: () => {
        this.message.set(this.i18n.t(item.active ? '{name} paused.' : '{name} resumed.', { name: item.description }));
        this.load();
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  remove(item: Recurring): void {
    if (!confirm(this.i18n.t('Stop "{name}"? Expenses already added are kept.', { name: item.description }))) {
      return;
    }
    this.api.delete(item.id).subscribe({
      next: () => {
        this.message.set(this.i18n.t('Recurring expense deleted.'));
        this.load();
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  runNow(): void {
    this.api.runNow().subscribe({
      next: ({ created }) => {
        this.message.set(this.i18n.t(created ? '{count} expense(s) added.' : 'Nothing is due yet.', { count: created }));
        this.load();
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  /** "5th" in English; in Arabic the plain number ("يوم 5"). */
  dayText(day: number): string {
    return this.i18n.lang() === 'ar' ? String(day) : ordinal(day);
  }

  // ----- Subscription finder -----
  acceptSuggestion(suggestion: SubscriptionSuggestion): void {
    this.api.acceptSuggestion(suggestion.key).subscribe({
      next: (item) => {
        this.message.set(
          this.i18n.t('"{name}" is now a recurring expense, from {date}.', { name: item.description, date: this.day.transform(item.next_due) }),
        );
        this.load();
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  dismissSuggestion(suggestion: SubscriptionSuggestion): void {
    this.api.dismissSuggestion(suggestion.key).subscribe({
      next: () => {
        this.suggestions.update((list) => list.filter((s) => s.key !== suggestion.key));
        this.message.set(this.i18n.t('OK, "{name}" will not be suggested again.', { name: suggestion.description }));
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }
}
