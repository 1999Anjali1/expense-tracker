import { Component, computed, inject, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import { LucidePaperclip, LucidePencil, LucideReceipt, LucideScissors, LucideTrash2 } from '@lucide/angular';

import { AccountService } from '../../core/account.service';
import { CategoryService } from '../../core/category.service';
import { I18nService } from '../../core/i18n/i18n.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { Expense, SortColumn, SortOption } from '../../core/models';
import { MoneyPipe } from '../../core/money.pipe';
import { sortArrow } from '../../core/sorting';
import { Badge, EmptyState, IconButton } from '../../shared/ui';
import { groupByDay } from './day-groups';
import { DayPipe } from '../../core/day.pipe';

/**
 * The list of expenses, used on the dashboard and on the Expenses page.
 * - `detailed`: account, tags, split receipt, receipt button, amount paid abroad.
 * - `sort`: when given, the column headers sort (the page keeps the sort itself).
 * - `byDay`: a heading row before each day ("Today", "Yesterday", "Mon 21 Dec") with the day's total.
 * A normal table on computers; on phones each row becomes a small card (same HTML, so screen
 * readers and tests still see rows and cells).
 */
@Component({
  selector: 'app-expense-table',
  imports: [DayPipe, Badge, EmptyState, IconButton, LucideScissors, MoneyPipe, RouterLink, TranslatePipe],
  templateUrl: './expense-table.html',
})
export class ExpenseTable {
  protected readonly cats = inject(CategoryService);
  protected readonly accounts = inject(AccountService);
  private readonly i18n = inject(I18nService);

  readonly expenses = input.required<Expense[]>();
  readonly editingId = input<number | null>(null);
  readonly detailed = input(false, { transform: (value: boolean | '') => value !== false });
  readonly loading = input(false);
  readonly sort = input<SortOption | null>(null);
  readonly emptyHeading = input('');
  readonly emptyText = input('');
  readonly byDay = input(false, { transform: (value: boolean | '') => value !== false });

  /** The rows in groups: one group per day when `byDay`, else one group with everything. */
  protected readonly groups = computed(() => {
    if (!this.byDay()) return [{ day: '', label: '', total: 0, items: this.expenses() }];
    this.i18n.lang(); // the labels change with the language
    return groupByDay(this.expenses(), {
      today: this.i18n.t('Today'),
      yesterday: this.i18n.t('Yesterday'),
      locale: this.i18n.locale(),
    });
  });

  readonly edit = output<Expense>();
  readonly delete = output<Expense>();
  readonly receipt = output<Expense>();
  readonly tag = output<string>();
  readonly split = output<string>(); // the split receipt's id
  readonly sortBy = output<SortColumn>();

  protected readonly Pencil = LucidePencil;
  protected readonly Trash = LucideTrash2;
  protected readonly Receipt = LucideReceipt;
  protected readonly Paperclip = LucidePaperclip;
  protected readonly columns: { key: SortColumn; label: string; end?: boolean }[] = [
    { key: 'date', label: 'Date' },
    { key: 'category', label: 'Category' },
    { key: 'description', label: 'Description' },
    { key: 'amount', label: 'Amount', end: true },
  ];

  protected arrow(column: SortColumn): string {
    const sort = this.sort();
    return sort ? sortArrow(sort, column) : '';
  }
}
