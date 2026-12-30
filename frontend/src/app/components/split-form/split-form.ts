import { Component, computed, effect, inject, input, output } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormArray, FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';

import { AccountService } from '../../core/account.service';
import { Category, SplitInput, SplitReceipt } from '../../core/models';
import { MoneyPipe } from '../../core/money.pipe';
import { parseTags } from '../../core/tag.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';

function today(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

/** Work in cents, so 0.1 + 0.2 really is 0.3. */
const cents = (amount: number) => Math.round((Number(amount) || 0) * 100);

/**
 * One receipt split across categories: the receipt total, then one line per category.
 * Saving is allowed only when the lines add up to the total exactly.
 * Like ExpenseForm, it does not call the API: it emits the data and the page saves it.
 */
@Component({
  selector: 'app-split-form',
  imports: [MoneyPipe, ReactiveFormsModule, TranslatePipe],
  templateUrl: './split-form.html',
  styleUrl: './split-form.css',
})
export class SplitForm {
  readonly categories = input.required<Category[]>();
  readonly receipt = input<SplitReceipt | null>(null); // set = edit mode
  readonly saving = input(false);
  readonly saved = output<SplitInput>();
  readonly cancelled = output<void>();

  protected readonly accounts = inject(AccountService);
  private readonly fb = inject(FormBuilder).nonNullable;

  protected readonly form = this.fb.group({
    total: [null as number | null, [Validators.required, Validators.min(0.01)]],
    description: ['', [Validators.required, Validators.maxLength(100)]],
    spent_on: [today(), Validators.required],
    account_id: [null as number | null],
    tags: [''],
    parts: this.fb.array([this.part('Food'), this.part('Shopping')]),
  });

  /** The form's value as a signal, so the totals below update while typing. */
  private readonly value = toSignal(this.form.valueChanges, { initialValue: this.form.getRawValue() });
  protected readonly assigned = computed(() =>
    (this.value().parts ?? []).reduce((sum, part) => sum + cents(part.amount ?? 0), 0),
  );
  /** How much of the total is not in any line yet (negative = too much). */
  protected readonly remaining = computed(() => (cents(this.value().total ?? 0) - this.assigned()) / 100);
  protected readonly duplicate = computed(() => {
    const names = (this.value().parts ?? []).map((part) => part.category);
    return new Set(names).size !== names.length;
  });

  constructor() {
    this.accounts.ensureLoaded();
    effect(() => {
      const receipt = this.receipt();
      if (receipt) {
        this.fill(receipt);
      }
    });
  }

  get parts(): FormArray {
    return this.form.controls.parts;
  }

  private part(category: Category, amount = 0) {
    return this.fb.group({
      category: [category, Validators.required],
      amount: [amount, [Validators.required, Validators.min(0.01)]],
    });
  }

  private fill(receipt: SplitReceipt): void {
    this.parts.clear();
    receipt.parts.forEach((p) => this.parts.push(this.part(p.category, p.amount)));
    this.form.patchValue({
      total: receipt.total,
      description: receipt.description,
      spent_on: receipt.spent_on,
      account_id: receipt.account_id,
      tags: receipt.tags.join(', '),
    });
  }

  addPart(): void {
    // Suggest a category that is not used yet, and the amount still left
    const used = new Set(this.parts.getRawValue().map((p: { category: string }) => p.category));
    const next = this.categories().find((c) => !used.has(c)) ?? this.categories()[0];
    this.parts.push(this.part(next, Math.max(this.remaining(), 0)));
  }

  removePart(index: number): void {
    this.parts.removeAt(index);
  }

  /** Put whatever is left of the total into this line. */
  fillRest(index: number): void {
    const control = this.parts.at(index).get('amount');
    control?.setValue((cents(control.value) + cents(this.remaining())) / 100);
  }

  submit(): void {
    if (this.form.invalid || this.remaining() !== 0 || this.duplicate() || this.parts.length < 2) {
      this.form.markAllAsTouched();
      return;
    }
    const { description, spent_on, account_id, tags, parts } = this.form.getRawValue();
    this.saved.emit({ description, spent_on, account_id, tags: parseTags(tags), parts });
  }
}
