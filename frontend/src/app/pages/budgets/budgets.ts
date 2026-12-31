import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { errorMessage } from '../../core/api-error';
import { MoneyPipe } from '../../core/money.pipe';
import { CategoryBudgetService } from '../../core/category-budget.service';
import { CategoryService } from '../../core/category.service';
import { BudgetLevel, Category, CategoryBudgetStatus } from '../../core/models';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { I18nService } from '../../core/i18n/i18n.service';
import { PageHeader, TextField } from '../../shared/ui';

function currentMonth(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
}

/** Short words for each level, shown as a chip on the card. */
const LEVEL_TEXT: Record<BudgetLevel, string> = {
  OK: 'On track',
  WARNING: 'Close to limit',
  OVER_BUDGET: 'Over budget',
  NO_BUDGET: 'No limit set',
};

@Component({
  selector: 'app-budgets',
  imports: [PageHeader, TextField, FormsModule, MoneyPipe, TranslatePipe],
  templateUrl: './budgets.html',
  styleUrl: './budgets.css',
})
export class BudgetsPage implements OnInit {
  protected readonly i18n = inject(I18nService);
  private readonly api = inject(CategoryBudgetService);
  private readonly cats = inject(CategoryService);

  protected readonly levelText = LEVEL_TEXT;
  protected readonly month = signal(currentMonth());
  protected readonly rows = signal<CategoryBudgetStatus[]>([]);
  protected readonly loading = signal(true);
  protected readonly saving = signal<Category | null>(null);
  protected readonly error = signal('');
  protected readonly message = signal('');

  protected readonly limitsSet = computed(() => this.rows().filter((row) => row.budget !== null).length);
  protected readonly overCount = computed(() => this.rows().filter((row) => row.level === 'OVER_BUDGET').length);

  ngOnInit(): void {
    this.cats.refresh().subscribe();
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.api.list(this.month()).subscribe({
      next: (rows) => {
        this.rows.set(rows);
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

  colorOf(category: Category): string {
    return this.cats.colorOf(category);
  }

  /** The bar never goes past full, even when the budget is exceeded. */
  fillWidth(row: CategoryBudgetStatus): number {
    return Math.min(row.percent ?? 0, 100);
  }

  /** Reads the number typed into the card's input and saves it as that category's limit. */
  save(row: CategoryBudgetStatus, input: HTMLInputElement): void {
    const amount = input.valueAsNumber;
    if (!(amount > 0)) {
      this.error.set(this.i18n.t('Enter an amount above 0.'));
      return;
    }
    this.saving.set(row.category);
    this.api.set(row.category, amount).subscribe({
      next: () => {
        this.message.set(this.i18n.t('Limit for {category} saved.', { category: this.i18n.t(row.category) }));
        this.saving.set(null);
        this.load();
      },
      error: (err) => {
        this.error.set(errorMessage(err));
        this.saving.set(null);
      },
    });
  }

  /** Turn "add unspent money to the next month" on or off; it starts with the current month. */
  carryOver(row: CategoryBudgetStatus, on: boolean): void {
    if (row.monthly_amount === null) return;
    this.saving.set(row.category);
    this.api.set(row.category, row.monthly_amount, on).subscribe({
      next: () => {
        this.message.set(
          this.i18n.t(
            on
              ? '{category}: what is left at the end of this month is added to the next one.'
              : '{category}: every month starts with the same limit again.',
            { category: this.i18n.t(row.category) },
          ),
        );
        this.saving.set(null);
        this.load();
      },
      error: (err) => {
        this.error.set(errorMessage(err));
        this.saving.set(null);
        this.load();
      },
    });
  }

  remove(row: CategoryBudgetStatus): void {
    if (!confirm(this.i18n.t('Remove the {category} limit?', { category: this.i18n.t(row.category) }))) {
      return;
    }
    this.api.remove(row.category).subscribe({
      next: () => {
        this.message.set(this.i18n.t('Limit for {category} removed.', { category: this.i18n.t(row.category) }));
        this.load();
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }
}
