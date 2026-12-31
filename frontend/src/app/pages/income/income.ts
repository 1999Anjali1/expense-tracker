import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormBuilder, FormsModule, ReactiveFormsModule, Validators } from '@angular/forms';

import { AccountService } from '../../core/account.service';
import { errorMessage } from '../../core/api-error';
import { MoneyPipe } from '../../core/money.pipe';
import { IncomeService } from '../../core/income.service';
import { Income, IncomeSource, IncomeInput } from '../../core/models';
import { I18nService } from '../../core/i18n/i18n.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { PageHeader, TextField } from '../../shared/ui';
import { DayPipe } from '../../core/day.pipe';

function currentMonth(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
}

function today(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

@Component({
  selector: 'app-income',
  imports: [TranslatePipe, DayPipe, PageHeader, TextField, MoneyPipe, FormsModule, ReactiveFormsModule],
  templateUrl: './income.html',
  styleUrl: './income.css',
})
export class IncomePage implements OnInit {
  protected readonly i18n = inject(I18nService);
  private readonly api = inject(IncomeService);
  protected readonly accounts = inject(AccountService);

  protected readonly month = signal(currentMonth());
  protected readonly sources = signal<IncomeSource[]>([]);
  protected readonly items = signal<Income[]>([]);
  protected readonly editing = signal<Income | null>(null);
  protected readonly loading = signal(true);
  protected readonly saving = signal(false);
  protected readonly error = signal('');
  protected readonly message = signal('');

  protected readonly total = computed(() => this.items().reduce((sum, item) => sum + item.amount, 0));

  /** Total per source this month, e.g. Salary 4500, Freelance 600 */
  protected readonly bySource = computed(() => {
    const totals = new Map<string, number>();
    for (const item of this.items()) {
      totals.set(item.source, (totals.get(item.source) ?? 0) + item.amount);
    }
    return [...totals.entries()].map(([source, amount]) => ({ source, amount }));
  });

  protected readonly form = inject(FormBuilder).nonNullable.group({
    amount: [null as number | null, [Validators.required, Validators.min(0.01)]],
    source: ['Salary' as IncomeSource, Validators.required],
    description: ['', Validators.maxLength(100)],
    received_on: [today(), Validators.required],
    account_id: [null as number | null],
  });

  ngOnInit(): void {
    this.accounts.ensureLoaded();
    this.api.sources().subscribe((sources) => this.sources.set(sources));
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.api.list(this.month()).subscribe({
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

  changeMonth(month: string): void {
    this.month.set(month || currentMonth());
    this.load();
  }

  edit(item: Income): void {
    this.editing.set(item);
    this.message.set('');
    this.form.setValue({
      amount: item.amount,
      source: item.source,
      description: item.description,
      received_on: item.received_on,
      account_id: item.account_id,
    });
  }

  cancelEdit(): void {
    this.editing.set(null);
    this.form.reset({ amount: null, source: 'Salary', description: '', received_on: today(), account_id: null });
  }

  save(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    const editing = this.editing();
    // Validation above made sure the amounts are filled in
    const data = this.form.getRawValue() as IncomeInput;
    const request = editing ? this.api.update(editing.id, data) : this.api.create(data);
    this.saving.set(true);
    request.subscribe({
      next: (saved) => {
        this.message.set(this.i18n.t(editing ? 'Updated income #{id}.' : 'Added income #{id}.', { id: saved.id }));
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

  remove(item: Income): void {
    if (!confirm(this.i18n.t('Delete this income ({source})?', { source: this.i18n.t(item.source) }))) {
      return;
    }
    this.api.delete(item.id).subscribe({
      next: () => {
        this.message.set(this.i18n.t('Income deleted.'));
        this.load();
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }
}
