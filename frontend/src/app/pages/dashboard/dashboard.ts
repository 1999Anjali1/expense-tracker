import { Component, OnInit, computed, effect, inject, signal, untracked } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { catchError, forkJoin, of } from 'rxjs';

import { ChartView } from '../../components/chart-view/chart-view';
import { ExpenseForm } from '../../components/expense-form/expense-form';
import { ExpenseTable } from '../../components/expense-table/expense-table';
import { LucideArrowRight, LucidePiggyBank, LucideTrendingUp, LucideWallet } from '@lucide/angular';
import { Badge, BadgeTone, Card, EmptyState, SelectField, SelectOption, TextField, ButtonDirective, PageHeader } from '../../shared/ui';
import { errorMessage } from '../../core/api-error';
import { MoneyPipe } from '../../core/money.pipe';
import { ExpenseDeleteService } from '../../core/expense-delete.service';
import { QuickAddService } from '../../core/quick-add.service';
import { OfflineQueueService } from '../../core/offline/offline-queue.service';
import { AuthService } from '../../core/auth.service';
import { categoryChartConfig, trendChartConfig } from '../../core/charts';
import { CategoryService } from '../../core/category.service';
import { CategoryBudgetService } from '../../core/category-budget.service';
import { ReportService } from '../../core/report.service';
import { monthPace } from '../../core/pace';
import { ExpenseService } from '../../core/expense.service';
import {
  BudgetLevel,
  CalendarDay,
  Category,
  CategoryBudgetStatus,
  Expense,
  ExpenseInput,
  Summary,
  TrendMonth,
} from '../../core/models';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { I18nService } from '../../core/i18n/i18n.service';
import { DayPipe } from '../../core/day.pipe';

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
  NO_BUDGET: 'var(--muted-text)',
};

/** Length of the ring's circle (2 × π × r, r = 48): the full ring. */
const RING = 2 * Math.PI * 48;

@Component({
  selector: 'app-dashboard',
  imports: [DayPipe, PageHeader, 
    Badge, ButtonDirective, Card, ChartView, EmptyState, ExpenseForm, ExpenseTable, FormsModule, LucideArrowRight, LucidePiggyBank,
    LucideTrendingUp, LucideWallet, MoneyPipe, RouterLink, SelectField, TextField, TranslatePipe,
  ],
  templateUrl: './dashboard.html',
})
export class DashboardPage implements OnInit {
  protected readonly i18n = inject(I18nService);
  private readonly api = inject(ExpenseService);
  private readonly auth = inject(AuthService);
  private readonly queue = inject(OfflineQueueService);
  private readonly deleter = inject(ExpenseDeleteService);
  private readonly reports = inject(ReportService);
  private readonly categoryBudgetApi = inject(CategoryBudgetService);

  // ----- State (signals): when one changes, the page updates automatically -----
  protected readonly month = signal(currentMonth());
  protected readonly categoryFilter = signal<Category | ''>('');
  protected readonly cats = inject(CategoryService);
  protected readonly categories = this.cats.names;
  protected readonly summary = signal<Summary | null>(null);
  protected readonly expenses = signal<Expense[]>([]);
  protected readonly trend = signal<TrendMonth[]>([]);
  protected readonly days = signal<CalendarDay[]>([]);
  protected readonly categoryBudgets = signal<CategoryBudgetStatus[]>([]);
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
  // ----- The hero card: "am I on track this month?" -----
  protected readonly pace = computed(() => monthPace(this.month(), this.days(), this.budget()?.budget ?? null));
  /** Whole number in the ring (100.7% does not fit). */
  protected readonly ringPercent = computed(() => Math.round(this.budget()?.percent ?? 0));
  /** The ring's filled part, as "filled empty" for stroke-dasharray. */
  protected readonly ringDash = computed(() => {
    const filled = (Math.min(this.budget()?.percent ?? 0, 100) / 100) * RING;
    return `${filled.toFixed(1)} ${RING.toFixed(1)}`;
  });
  protected readonly paceText = computed(() => {
    const ahead = this.pace().aheadPercent;
    if (ahead === null || this.pace().daysLeft === 0) return '';
    if (Math.abs(ahead) < 2) return this.i18n.t('Right on plan');
    return this.i18n.t(ahead > 0 ? '{n}% faster than plan' : '{n}% slower than plan', { n: Math.abs(ahead) });
  });
  /** Category limits that are set, the fullest first. */
  protected readonly limitBars = computed(() =>
    this.categoryBudgets()
      .filter((row) => row.budget)
      .sort((a, b) => (b.percent ?? 0) - (a.percent ?? 0))
      .slice(0, 5),
  );
  protected readonly recent = computed(() =>
    [...this.expenses()].sort((a, b) => b.spent_on.localeCompare(a.spent_on) || b.id - a.id).slice(0, 5),
  );
  protected readonly colorOf = (name: string) => this.cats.colorOf(name);
  protected levelColorOf(level: BudgetLevel): string {
    return LEVEL_COLORS[level];
  }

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
    trendChartConfig(this.trend(), this.budget()?.monthly_amount ?? null, this.auth.currency(), this.chartLanguage()),
  );

  constructor() {
    // An expense was added (or undone) with Quick add: show it
    const quickAdd = inject(QuickAddService);
    effect(() => {
      if (quickAdd.changed()) untracked(() => this.refresh());
    });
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
      // Extras for the hero card and the limit bars: the page still works without them
      calendar: this.reports.calendar(this.month()).pipe(catchError(() => of(null))),
      limits: this.categoryBudgetApi.list(this.month()).pipe(catchError(() => of([]))),
    }).subscribe({
      next: ({ summary, expenses, trend, calendar, limits }) => {
        this.summary.set(summary);
        this.expenses.set(expenses);
        this.trend.set(trend);
        this.days.set(calendar?.days ?? []);
        this.categoryBudgets.set(limits);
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

  /** Deleted at once; the message at the bottom offers Undo. */
  async remove(expense: Expense): Promise<void> {
    if (await this.deleter.remove(expense)) {
      if (this.editing()?.id === expense.id) this.editing.set(null);
      this.refresh();
    }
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

  /** Turn "add unspent money to the next month" on or off; it starts with the current month. */
  carryOver(on: boolean): void {
    const amount = this.budget()?.monthly_amount;
    if (!amount) return;
    this.api.setBudget(amount, on).subscribe({
      next: () => this.refresh(),
      error: (err) => {
        this.error.set(errorMessage(err));
        this.refresh();
      },
    });
  }
}
