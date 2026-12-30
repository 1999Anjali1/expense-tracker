import { Component, OnInit, computed, inject, signal } from '@angular/core';

import { errorMessage } from '../../core/api-error';
import { CategoryService } from '../../core/category.service';
import { ExpenseService } from '../../core/expense.service';
import { CalendarBill, CalendarDay, CalendarMonth, Expense } from '../../core/models';
import { MoneyPipe } from '../../core/money.pipe';
import { ReportService } from '../../core/report.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { I18nService } from '../../core/i18n/i18n.service';
import { PageHeader } from '../../shared/ui';


function thisMonth(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
}

function todayText(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

/** "2026-12" + 1 -> "2027-01" */
function addMonths(month: string, n: number): string {
  const [year, mon] = month.split('-').map(Number);
  const d = new Date(year, mon - 1 + n, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
}

/** One square of the calendar: a real day, or an empty square before the 1st. */
interface Cell {
  day: CalendarDay | null;
  bills: CalendarBill[];
}

@Component({
  selector: 'app-calendar',
  imports: [PageHeader, MoneyPipe, TranslatePipe],
  templateUrl: './calendar.html',
  styleUrl: './calendar.css',
})
export class CalendarPage implements OnInit {
  protected readonly i18n = inject(I18nService);
  private readonly reports = inject(ReportService);
  private readonly expenses = inject(ExpenseService);
  protected readonly cats = inject(CategoryService);

  /** Sun..Sat in the current language (the week starts on Sunday, as in Qatar).
   *  4 January 2026 was a Sunday, so it and the 6 days after it give the names. */
  protected readonly weekdays = computed(() => {
    const format = new Intl.DateTimeFormat(this.i18n.locale(), { weekday: 'short' });
    return Array.from({ length: 7 }, (_, i) => format.format(new Date(2026, 0, 4 + i)));
  });
  protected readonly today = todayText();
  protected readonly month = signal(thisMonth());
  protected readonly data = signal<CalendarMonth | null>(null);
  protected readonly error = signal('');
  protected readonly selected = signal<string | null>(null); // "2026-12-09"
  protected readonly dayExpenses = signal<Expense[]>([]);
  protected readonly loadingDay = signal(false);

  protected readonly title = computed(() => {
    const [year, mon] = this.month().split('-').map(Number);
    return new Date(year, mon - 1, 1).toLocaleDateString(this.i18n.locale(), { month: 'long', year: 'numeric' });
  });

  /** The squares: empty ones until the weekday of the 1st, then one per day. */
  protected readonly cells = computed<Cell[]>(() => {
    const data = this.data();
    if (!data) {
      return [];
    }
    const [year, mon] = data.month.split('-').map(Number);
    const blanks = new Date(year, mon - 1, 1).getDay();
    const cells: Cell[] = Array.from({ length: blanks }, () => ({ day: null, bills: [] }));
    for (const day of data.days) {
      cells.push({ day, bills: data.bills.filter((bill) => bill.date === day.date) });
    }
    return cells;
  });

  protected readonly selectedDay = computed(() => this.data()?.days.find((d) => d.date === this.selected()) ?? null);
  protected readonly selectedBills = computed(() => this.data()?.bills.filter((b) => b.date === this.selected()) ?? []);

  ngOnInit(): void {
    this.cats.refresh().subscribe();
    this.load();
  }

  load(): void {
    this.reports.calendar(this.month()).subscribe({
      next: (data) => {
        this.data.set(data);
        this.error.set('');
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  go(n: number): void {
    this.month.set(addMonths(this.month(), n));
    this.selected.set(null);
    this.load();
  }

  goToday(): void {
    this.month.set(thisMonth());
    this.load();
    this.select(this.today);
  }

  /** Colour strength: busier days are darker (0 = nothing spent). */
  heat(day: CalendarDay): number {
    const busiest = this.data()?.busiest_day ?? 0;
    return busiest > 0 && day.spent > 0 ? 0.12 + 0.6 * (day.spent / busiest) : 0;
  }

  /** "83.5" -> "84": the squares have room for whole numbers only. */
  short(amount: number): string {
    return Math.round(amount).toLocaleString('en-US');
  }

  dayNumber(date: string): number {
    return Number(date.slice(8));
  }

  label(cell: Cell): string {
    const day = cell.day!;
    const i18n = this.i18n;
    const parts = [`${this.dayNumber(day.date)} ${this.title()}`];
    parts.push(
      day.spent
        ? i18n.t(day.expenses === 1 ? 'spent {amount} on 1 expense' : 'spent {amount} on {count} expenses', {
            amount: day.spent.toFixed(2),
            count: day.expenses,
          })
        : i18n.t('nothing spent'),
    );
    if (day.income) {
      parts.push(i18n.t('received {amount}', { amount: day.income.toFixed(2) }));
    }
    if (cell.bills.length) {
      parts.push(i18n.t(cell.bills.length === 1 ? '1 bill due' : '{count} bills due', { count: cell.bills.length }));
    }
    return parts.join(this.i18n.rtl() ? '، ' : ', ');
  }

  select(date: string): void {
    this.selected.set(date);
    this.dayExpenses.set([]);
    const day = this.data()?.days.find((d) => d.date === date);
    if (!day?.expenses) {
      return;
    }
    this.loadingDay.set(true);
    this.expenses
      .search({ q: '', category: '', date_from: date, date_to: date, account_id: '', tag: '', sort: '-amount', page: 1, page_size: 100 })
      .subscribe({
        next: (page) => {
          this.dayExpenses.set(page.items);
          this.loadingDay.set(false);
        },
        error: (err) => {
          this.error.set(errorMessage(err));
          this.loadingDay.set(false);
        },
      });
  }
}
