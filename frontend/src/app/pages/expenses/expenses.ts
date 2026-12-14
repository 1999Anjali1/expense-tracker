import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { catchError, debounceTime, of, switchMap, tap } from 'rxjs';

import { ExpenseForm } from '../../components/expense-form/expense-form';
import { AccountService } from '../../core/account.service';
import { errorMessage } from '../../core/api-error';
import { CategoryService } from '../../core/category.service';
import { MoneyPipe } from '../../core/money.pipe';
import { ExpenseService } from '../../core/expense.service';
import {
  Category,
  Expense,
  ExpenseInput,
  ExpensePage,
  SearchParams,
  SortColumn,
  SortOption,
} from '../../core/models';
import { nextSort, sortArrow } from '../../core/sorting';

@Component({
  selector: 'app-expenses',
  imports: [MoneyPipe, FormsModule, ExpenseForm],
  templateUrl: './expenses.html',
  styleUrl: './expenses.css',
})
export class ExpensesPage {
  private readonly api = inject(ExpenseService);
  protected readonly pageSize = 10;

  // ----- Filters (each one is a signal) -----
  protected readonly query = signal('');
  protected readonly category = signal<Category | ''>('');
  protected readonly dateFrom = signal('');
  protected readonly dateTo = signal('');
  protected readonly accountId = signal<number | ''>('');
  protected readonly tag = signal(inject(ActivatedRoute).snapshot.queryParamMap.get('tag') ?? '');
  protected readonly accounts = inject(AccountService);
  protected readonly sort = signal<SortOption>('-date');
  protected readonly page = signal(1);
  private readonly reloadCount = signal(0); // increase it to load the same page again

  // ----- Data and page state -----
  protected readonly cats = inject(CategoryService);
  protected readonly categories = this.cats.names;
  protected readonly result = signal<ExpensePage | null>(null);
  protected readonly loading = signal(true);
  protected readonly error = signal('');
  protected readonly message = signal('');
  protected readonly formOpen = signal(false);
  protected readonly editing = signal<Expense | null>(null);
  protected readonly saving = signal(false);

  /** All filters together. When any of them changes, this changes too. */
  private readonly params = computed<SearchParams>(() => ({
    q: this.query().trim(),
    category: this.category(),
    date_from: this.dateFrom(),
    date_to: this.dateTo(),
    account_id: this.accountId(),
    tag: this.tag(),
    sort: this.sort(),
    page: this.page(),
    page_size: this.pageSize,
  }));

  protected readonly hasFilters = computed(
    () => !!(this.query() || this.category() || this.dateFrom() || this.dateTo() || this.accountId() || this.tag()),
  );

  protected readonly showing = computed(() => {
    const result = this.result();
    if (!result || result.total === 0) {
      return '';
    }
    const first = (result.page - 1) * result.page_size + 1;
    const last = first + result.items.length - 1;
    return `${first}–${last} of ${result.total}`;
  });

  protected readonly pageTotal = computed(() =>
    (this.result()?.items ?? []).reduce((sum, expense) => sum + expense.amount, 0),
  );

  constructor() {
    this.accounts.ensureLoaded();
    this.cats.refresh().subscribe();

    // Turn the signals into a stream of searches:
    // wait until typing pauses (debounceTime), and cancel an older search when a new one starts (switchMap).
    toObservable(computed(() => ({ params: this.params(), reload: this.reloadCount() })))
      .pipe(
        debounceTime(250),
        tap(() => this.loading.set(true)),
        switchMap(({ params }) =>
          this.api.search(params).pipe(
            catchError((err) => {
              this.error.set(errorMessage(err));
              return of(null);
            }),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((result) => {
        this.loading.set(false);
        if (!result) {
          return;
        }
        if (result.items.length === 0 && result.page > 1) {
          this.page.set(result.pages); // e.g. the last item of the last page was deleted
          return;
        }
        this.result.set(result);
        this.error.set('');
      });
  }

  // ----- Filters: changing a filter goes back to page 1 -----
  setQuery(value: string): void {
    this.query.set(value);
    this.page.set(1);
  }

  setAccount(value: number | ''): void {
    this.accountId.set(value ?? '');
    this.page.set(1);
  }

  setCategory(value: Category | ''): void {
    this.category.set(value);
    this.page.set(1);
  }

  /** Show only expenses with this tag ('' = any). Clicking a tag chip calls this. */
  setTag(value: string): void {
    this.tag.set(value);
    this.page.set(1);
  }

  setDateFrom(value: string): void {
    this.dateFrom.set(value ?? '');
    this.page.set(1);
  }

  setDateTo(value: string): void {
    this.dateTo.set(value ?? '');
    this.page.set(1);
  }

  clearFilters(): void {
    this.query.set('');
    this.category.set('');
    this.dateFrom.set('');
    this.dateTo.set('');
    this.accountId.set('');
    this.tag.set('');
    this.page.set(1);
  }

  // ----- Sorting and pages -----
  sortBy(column: SortColumn): void {
    this.sort.update((current) => nextSort(current, column));
    this.page.set(1);
  }

  arrow(column: SortColumn): string {
    return sortArrow(this.sort(), column);
  }

  goTo(page: number): void {
    this.page.set(page);
  }

  // ----- Add / edit / delete -----
  openAdd(): void {
    this.editing.set(null);
    this.message.set('');
    this.formOpen.set(true);
  }

  edit(expense: Expense): void {
    this.editing.set(expense);
    this.message.set('');
    this.formOpen.set(true);
  }

  closeForm(): void {
    this.formOpen.set(false);
    this.editing.set(null);
  }

  save(data: ExpenseInput): void {
    const editing = this.editing();
    const request = editing ? this.api.update(editing.id, data) : this.api.create(data);
    this.saving.set(true);
    request.subscribe({
      next: (expense) => {
        this.message.set(`${editing ? 'Updated' : 'Added'} expense #${expense.id}.`);
        this.saving.set(false);
        this.closeForm();
        this.reloadCount.update((n) => n + 1);
      },
      error: (err) => {
        this.error.set(errorMessage(err));
        this.saving.set(false);
      },
    });
  }

  remove(expense: Expense): void {
    if (!confirm(`Delete "${expense.description}"?`)) {
      return;
    }
    this.api.delete(expense.id).subscribe({
      next: () => {
        this.message.set(`Deleted "${expense.description}".`);
        this.reloadCount.update((n) => n + 1);
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }
}
