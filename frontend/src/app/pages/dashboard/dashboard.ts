import { Component, OnInit, computed, effect, inject, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { forkJoin } from 'rxjs';

import { ChartView } from '../../components/chart-view/chart-view';
import { ExpenseForm } from '../../components/expense-form/expense-form';
import { ExpenseTable } from '../../components/expense-table/expense-table';
import { LucidePiggyBank, LucideTrendingUp, LucideWallet } from '@lucide/angular';
import { Badge, BadgeTone, Card, ConfirmService, EmptyState, SelectField, SelectOption, TextField, ButtonDirective } from '../../shared/ui';
import { errorMessage } from '../../core/api-error';
import { MoneyPipe } from '../../core/money.pipe';
import { OfflineQueueService } from '../../core/offline/offline-queue.service';
import { AuthService } from '../../core/auth.service';
import { categoryChartConfig, trendChartConfig } from '../../core/charts';
import { CategoryService } from '../../core/category.service';
import { ExpenseService } from '../../core/expense.service';
import {
  BudgetLevel,
  Category,
  Expense,
  ExpenseInput,
  Summary,
  TrendMonth,
} from '../../core/models';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { I18nService } from '../../core/i18n/i18n.service';

function currentMonth(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
}

const LEVEL_TONES: Record<BudgetLevel, BadgeTone> = { OK: 'ok', WARNING: 'warn', OVER_BUDGET: 'bad', NO_BUDGET: 'neutral' };
const LEVEL_TEXT: Record<BudgetLevel, string> = {
  OK: 'On track',
  WARNING: 'Close to limit',
  OVER_BUDGET: 'Over budget',
  NO_BUDGET: 'No limit set',
};

const LEVEL_COLORS: Record<BudgetLevel, string> = {
  OK: 'var(--ok)',
  WARNING: 'var(--warn)',
  OVER_BUDGET: 'var(--over)',
  NO_BUDGET: '#888',
};

@Component({
  selector: 'app-dashboard',
  imports: [
    Badge, ButtonDirective, Card, ChartView, EmptyState, ExpenseForm, ExpenseTable, FormsModule, LucidePiggyBank,
    LucideTrendingUp, LucideWallet, MoneyPipe, RouterLink, SelectField, TextField, TranslatePipe,
  ],
  templateUrl: './dashboard.html',
})
export class DashboardPage implements OnInit {
  protected readonly i18n = inject(I18nService);
  private readonly api = inject(ExpenseService);
  private readonly auth = inject(AuthService);
  private readonly queue = inject(OfflineQueueService);
  private readonly confirm = inject(ConfirmService);

  // ----- State (signals): when one changes, the page updates automatically -----
  protected readonly month = signal(currentMonth());
  protected readonly categoryFilter = signal<Category | ''>('');
  protected readonly cats = inject(CategoryService);
  protected readonly categories = this.cats.names;
  protected readonly summary = signal<Summary | null>(null);
  protected readonly expenses = signal<Expense[]>([]);
  protected readonly trend = signal<TrendMonth[]>([]);
  protected readonly editing = signal<Expense | null>(null);
  protected readonly loading = signal(true);
  protected readonly saving = signal(false);
  protected readonly error = signal('');
  protected readonly message = signal('');
  protected budgetInput: number | null = null;

  // ----- Derived values (computed): recalculated only when their signals change -----
  protected readonly budget = computed(() => this.summary()?.budget ?? null);
  protected readonly budgetBarWidth = computed(() => Math.min(this.budget()?.percent ?? 0, 100));
  protected readonly levelColor = computed(() => LEVEL_COLORS[this.budget()?.level ?? 'NO_BUDGET']);
  protected readonly levelTone = computed((): BadgeTone => LEVEL_TONES[this.budget()?.level ?? 'NO_BUDGET']);
  protected readonly levelText = computed(() => LEVEL_TEXT[this.budget()?.level ?? 'NO_BUDGET']);
  protected readonly categoryFilterOptions = computed((): SelectOption<string>[] => {
    this.i18n.lang();
    return [
      { value: '', label: this.i18n.t('All categories') },
      ...this.cats.allNames().map((name) => ({ value: name, label: this.i18n.t(name) })),
    ];
  });
  protected readonly filteredTotal = computed(() =>
    this.expenses().reduce((sum, expense) => sum + expense.amount, 0),
  );
  protected readonly savingsNegative = computed(() => (this.summary()?.savings ?? 0) < 0);

  /** Reading lang() here makes the charts redraw when the language changes. */
  private readonly chartLanguage = computed(() => ({
    lang: this.i18n.lang(),
    t: (text: string) => this.i18n.t(text),
    locale: this.i18n.locale(),
    rtl: this.i18n.rtl(),
  }));

  // Chart settings are computed from the data: new data -> new chart
  protected readonly categoryChart = computed(() => {
    const items = this.summary()?.by_category ?? [];
    const colorOf = (name: string) => this.cats.colorOf(name);
    return items.length ? categoryChartConfig(items, this.auth.currency(), colorOf, this.chartLanguage()) : null;
  });
  protected readonly trendChart = computed(() =>
    trendChartConfig(this.trend(), this.budget()?.budget ?? null, this.auth.currency(), this.chartLanguage()),
  );

  constructor() {
    // Expenses added offline were just sent: show them
    effect(() => {
      if (this.queue.syncedVersion()) untracked(() => this.refresh());
    });
  }

  ngOnInit(): void {
    this.cats.refresh().subscribe();
    this.refresh();
  }

  /** Load the summary and the expense list together. */
  refresh(): void {
    this.loading.set(true);
    forkJoin({
      summary: this.api.summary(this.month()),
      expenses: this.api.list(this.month(), this.categoryFilter()),
      trend: this.api.trend(this.month()),
    }).subscribe({
      next: ({ summary, expenses, trend }) => {
        this.summary.set(summary);
        this.expenses.set(expenses);
        this.trend.set(trend);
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
    this.month.set(month || currentMonth()); // an empty box goes back to this month
    this.refresh();
  }

  changeCategory(category: Category | ''): void {
    this.categoryFilter.set(category);
    this.refresh();
  }

  save(data: ExpenseInput): void {
    const editing = this.editing();
    const request = editing ? this.api.update(editing.id, data) : this.queue.createOrKeep(data);
    this.saving.set(true);
    request.subscribe({
      next: (expense) => {
        if (!expense) {
          this.keptOffline();
          return;
        }
        this.message.set(this.i18n.t(editing ? 'Updated expense #{id}.' : 'Added expense #{id}.', { id: expense.id }));
        this.saving.set(false);
        this.editing.set(null);
        this.refresh();
      },
      error: (err) => {
        this.message.set('');
        this.error.set(errorMessage(err));
        this.saving.set(false);
      },
    });
  }

  /** No network: the expense waits on this device (the banner at the top shows it). */
  private keptOffline(): void {
    this.message.set(this.i18n.t('No network: the expense is kept on this device and sent when you are back online.'));
    this.error.set('');
    this.saving.set(false);
  }

  async remove(expense: Expense): Promise<void> {
    const yes = await this.confirm.ask({ title: this.i18n.t('Delete "{name}"?', { name: expense.description }), danger: true });
    if (!yes) {
      return;
    }
    this.api.delete(expense.id).subscribe({
      next: () => this.refresh(),
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  saveBudget(): void {
    if (!this.budgetInput || this.budgetInput <= 0) {
      return;
    }
    this.api.setBudget(this.budgetInput).subscribe({
      next: () => {
        this.budgetInput = null;
        this.refresh();
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }
}
