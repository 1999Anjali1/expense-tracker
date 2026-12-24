import { Component, ElementRef, computed, effect, inject, signal, untracked, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { LucideDelete, LucideX } from '@lucide/angular';

import { errorMessage } from '../../core/api-error';
import { AuthService } from '../../core/auth.service';
import { CategoryService } from '../../core/category.service';
import { ExpenseService } from '../../core/expense.service';
import { I18nService } from '../../core/i18n/i18n.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { Expense, ExpenseInput } from '../../core/models';
import { OfflineQueueService } from '../../core/offline/offline-queue.service';
import { QuickAddService } from '../../core/quick-add.service';
import { KeypadKey, keyFromKeyboard, pressKey, typedAmount } from './keypad';

const LAST_CATEGORY = 'quick-add-category';

function isoDate(daysAgo = 0): string {
  const day = new Date();
  day.setDate(day.getDate() - daysAgo);
  return `${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, '0')}-${String(day.getDate()).padStart(2, '0')}`;
}

function readLastCategory(): string | null {
  try {
    return localStorage.getItem(LAST_CATEGORY);
  } catch {
    return null; // storage can be blocked (private mode): just start with the first category
  }
}

/**
 * Quick add: an expense in a few taps.
 * A half-height sheet on the phone (a small window on the computer) with a keypad, the
 * categories as chips, an optional "what for", today or yesterday, and Add.
 * After adding, a short message with Undo shows at the bottom.
 */
@Component({
  selector: 'app-quick-add',
  imports: [FormsModule, LucideDelete, LucideX, TranslatePipe],
  templateUrl: './quick-add.html',
})
export class QuickAdd {
  private readonly sheet = viewChild.required<ElementRef<HTMLDialogElement>>('sheet');
  private readonly service = inject(QuickAddService);
  private readonly queue = inject(OfflineQueueService);
  private readonly expenses = inject(ExpenseService);
  private readonly router = inject(Router);
  private readonly i18n = inject(I18nService);
  protected readonly cats = inject(CategoryService);
  protected readonly currency = inject(AuthService).currency;

  protected readonly keys: KeypadKey[] = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '.', '0', 'back'];
  protected readonly typed = signal('');
  protected readonly category = signal('Food');
  protected readonly note = signal('');
  protected readonly daysAgo = signal(0); // 0 = today, 1 = yesterday
  protected readonly saving = signal(false);
  protected readonly error = signal('');

  protected readonly amount = computed(() => typedAmount(this.typed()));
  /** The amount as shown: 1,250.5 (grouped, but exactly the decimals that were typed). */
  protected readonly display = computed(() => {
    const [whole, decimals] = (this.typed() || '0').split('.');
    const grouped = Number(whole).toLocaleString('en-US');
    return decimals === undefined ? grouped : `${grouped}.${decimals}`;
  });

  // The message after adding, with Undo
  protected readonly toast = signal('');
  protected readonly undoable = signal<Expense | null>(null);
  private toastTimer: ReturnType<typeof setTimeout> | undefined;

  constructor() {
    effect(() => {
      if (this.service.openRequests()) untracked(() => this.open());
    });
  }

  private open(): void {
    this.cats.ensureLoaded();
    const names = this.cats.names();
    const last = readLastCategory();
    this.category.set(last && (names.length === 0 || names.includes(last)) ? last : names[0] ?? 'Food');
    this.typed.set('');
    this.note.set('');
    this.daysAgo.set(0);
    this.error.set('');
    const sheet = this.sheet().nativeElement;
    if (!sheet.open) sheet.showModal();
  }

  protected close(): void {
    const sheet = this.sheet().nativeElement;
    if (sheet.open) sheet.close();
  }

  protected press(key: KeypadKey): void {
    this.typed.update((typed) => pressKey(typed, key));
    this.error.set('');
  }

  /** Typing on a computer keyboard works too (but not while writing in the "what for" box). */
  protected onKey(event: KeyboardEvent): void {
    if (event.target instanceof HTMLInputElement) return;
    if (event.key === 'Enter') {
      event.preventDefault();
      this.save();
      return;
    }
    const key = keyFromKeyboard(event.key);
    if (key && !event.ctrlKey && !event.metaKey) {
      event.preventDefault();
      this.press(key);
    }
  }

  protected keyLabel(key: KeypadKey): string {
    return key === 'back' ? this.i18n.t('Delete one digit') : key === '.' ? this.i18n.t('Decimal point') : key;
  }

  /** "More details": the full form on the expenses page. */
  protected moreDetails(): void {
    this.close();
    void this.router.navigate(['/expenses'], { queryParams: { add: 1 } });
  }

  protected save(): void {
    if (this.saving()) return;
    if (this.amount() <= 0) {
      this.error.set(this.i18n.t('Type an amount first.'));
      return;
    }
    const category = this.category();
    const data: ExpenseInput = {
      amount: this.amount(),
      category,
      description: this.note().trim() || this.i18n.t(category), // no note: the category is the name
      spent_on: isoDate(this.daysAgo()),
      account_id: null,
      tags: [],
      original_amount: null,
      original_currency: null,
      exchange_rate: null,
    };
    try {
      localStorage.setItem(LAST_CATEGORY, category);
    } catch {
      // not important: next time starts with the first category
    }
    this.saving.set(true);
    this.queue.createOrKeep(data).subscribe({
      next: (expense) => {
        this.saving.set(false);
        this.close();
        this.service.notifyChanged();
        const amount = `${this.currency()} ${this.display()}`;
        if (expense) {
          this.showToast(this.i18n.t('Added {amount} · {category}', { amount, category: this.i18n.t(category) }), expense);
        } else {
          this.showToast(this.i18n.t('No network: kept on this device, sent when you are back online.'), null);
        }
      },
      error: (err) => {
        this.saving.set(false);
        this.error.set(errorMessage(err));
      },
    });
  }

  protected undo(): void {
    const expense = this.undoable();
    if (!expense) return;
    this.undoable.set(null);
    this.expenses.delete(expense.id).subscribe({
      next: () => {
        this.service.notifyChanged();
        this.showToast(this.i18n.t('Undone: the expense was removed.'), null);
      },
      error: (err) => this.showToast(errorMessage(err), null),
    });
  }

  private showToast(text: string, undoable: Expense | null): void {
    clearTimeout(this.toastTimer);
    this.toast.set(text);
    this.undoable.set(undoable);
    // Long enough to read and press Undo
    this.toastTimer = setTimeout(() => {
      this.toast.set('');
      this.undoable.set(null);
    }, 6000);
  }
}
