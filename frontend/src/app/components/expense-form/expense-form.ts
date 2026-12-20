import { Component, DestroyRef, computed, effect, inject, input, output, signal } from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { debounceTime, filter, merge, switchMap } from 'rxjs';

import { AccountService } from '../../core/account.service';
import { AuthService } from '../../core/auth.service';
import { Category, Currency, Expense, ExpenseInput } from '../../core/models';
import { MoneyPipe } from '../../core/money.pipe';
import { RateService } from '../../core/rate.service';
import { parseTags } from '../../core/tag.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { I18nService } from '../../core/i18n/i18n.service';
import { ButtonDirective, FIELD_CLASSES, SelectField, SelectOption, TextField } from '../../shared/ui';

function today(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

const CURRENCIES: Currency[] = ['QAR', 'AED', 'SAR', 'KWD', 'BHD', 'OMR', 'INR', 'USD', 'EUR', 'GBP'];

/**
 * Add / edit form. It does NOT call the API to save:
 * it only emits the data, and the parent page decides what to do with it.
 *
 * Paid in another currency (e.g. INR on a trip)? Pick it: the rate of that day is filled in
 * (or type your bank's rate), and the amount in your own currency is shown before saving.
 */
@Component({
  selector: 'app-expense-form',
  imports: [ButtonDirective, MoneyPipe, ReactiveFormsModule, SelectField, TextField, TranslatePipe],
  templateUrl: './expense-form.html',
})
export class ExpenseForm {
  protected readonly i18n = inject(I18nService);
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
  private readonly rates = inject(RateService);
  protected readonly home = inject(AuthService).currency; // your own currency (a signal)
  protected readonly currencyOptions: SelectOption<string>[] = CURRENCIES.map((c) => ({ value: c, label: c }));
  protected readonly fieldClasses = FIELD_CLASSES;
  /** Category names in the current language (the value stays the real name). */
  protected readonly categoryOptions = computed(() => {
    this.i18n.lang();
    return this.options().map((name) => ({ value: name, label: this.i18n.t(name) }));
  });
  protected readonly accountOptions = computed((): SelectOption<number | null>[] => [
    { value: null, label: this.i18n.t('No account') },
    ...this.accounts.accounts().map((account) => ({ value: account.id, label: account.name })),
  ]);
  protected readonly rateLoading = signal(false);
  protected readonly rateError = signal('');
  private filling = false; // true while the form is filled in from an expense (no rate lookup)

  protected readonly form = inject(FormBuilder).nonNullable.group({
    amount: [null as number | null, [Validators.required, Validators.min(0.01)]], // empty: ready to type
    currency: ['QAR' as Currency, Validators.required],
    rate: [null as number | null, Validators.min(0.00000001)], // 1 currency = rate home currency
    category: ['Food' as Category, Validators.required],
    description: ['', [Validators.required, Validators.maxLength(100)]],
    spent_on: [today(), Validators.required],
    account_id: [null as number | null],
    tags: ['', Validators.maxLength(300)], // typed as text: "trip-india, work"
  });

  /** The form's values as a signal, so the converted amount updates while typing. */
  private readonly value = toSignal(this.form.valueChanges, { initialValue: this.form.getRawValue() });
  protected readonly foreign = computed(() => (this.value().currency ?? this.home()) !== this.home());
  /** What it is in your own currency (null until the rate is known). */
  protected readonly converted = computed(() => {
    const { amount, rate } = this.value();
    return this.foreign() && amount && rate ? Math.round(amount * rate * 100) / 100 : null;
  });

  constructor() {
    this.accounts.ensureLoaded();
    // Whenever the parent gives us a different expense, fill (or reset) the form
    effect(() => {
      const expense = this.expense();
      this.filling = true;
      if (expense) {
        this.form.setValue({
          amount: expense.original_amount ?? expense.amount,
          currency: expense.original_currency ?? this.home(),
          rate: expense.exchange_rate,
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
      this.filling = false;
    });

    // Another currency picked, or the date changed: look up that day's rate
    const controls = this.form.controls;
    merge(controls.currency.valueChanges, controls.spent_on.valueChanges)
      .pipe(
        // (the control's own value: the form's combined value is updated a moment later)
        filter(() => !this.filling && controls.currency.value !== this.home()),
        debounceTime(300),
        switchMap(() => {
          this.rateLoading.set(true);
          this.rateError.set('');
          return this.rates.get(controls.currency.value, controls.spent_on.value);
        }),
        takeUntilDestroyed(inject(DestroyRef)),
      )
      .subscribe({
        next: (rate) => {
          this.rateLoading.set(false);
          controls.rate.setValue(rate.rate);
        },
        error: () => {
          this.rateLoading.set(false);
          this.rateError.set(this.i18n.t('Could not get the rate. Type it yourself (e.g. from your bank).'));
        },
      });
  }

  submit(): void {
    if (this.form.invalid || (this.foreign() && !this.form.controls.rate.value)) {
      this.form.markAllAsTouched();
      return;
    }
    const { tags, currency, rate, amount: typed, ...rest } = this.form.getRawValue();
    const amount = typed ?? 0; // never null here: the form is valid (required, above 0)
    const base = { ...rest, tags: parseTags(tags) };
    if (this.foreign() && rate) {
      this.saved.emit({
        ...base,
        amount: Math.round(amount * rate * 100) / 100,
        original_amount: amount,
        original_currency: currency,
        exchange_rate: rate,
      });
    } else {
      this.saved.emit({ ...base, amount, original_amount: null, original_currency: null, exchange_rate: null });
    }
  }

  reset(): void {
    this.form.reset({
      amount: null,
      currency: this.home(),
      rate: null,
      category: 'Food',
      description: '',
      spent_on: today(),
      account_id: null,
      tags: '',
    });
    this.rateError.set('');
  }
}
