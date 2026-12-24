import { Component, computed, effect, inject, signal, untracked } from '@angular/core';
import { takeUntilDestroyed, toObservable } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { catchError, debounceTime, of, switchMap, tap } from 'rxjs';

import { ExpenseForm } from '../../components/expense-form/expense-form';
import { ReceiptViewer } from '../../components/receipt-viewer/receipt-viewer';
import { QuickAddService } from '../../core/quick-add.service';
import { ReceiptService } from '../../core/receipt.service';
import { SplitForm } from '../../components/split-form/split-form';
import { AccountService } from '../../core/account.service';
import { errorMessage } from '../../core/api-error';
import { CategoryService } from '../../core/category.service';
import { MoneyPipe } from '../../core/money.pipe';
import { ExpenseService } from '../../core/expense.service';
import { OfflineQueueService } from '../../core/offline/offline-queue.service';
import { ExpenseTable } from '../../components/expense-table/expense-table';
import { LucideCamera, LucidePlus, LucideScissors, LucideX } from '@lucide/angular';
import {
  ButtonDirective, Card, ConfirmService, IconButton, SearchField, SelectField, SelectOption, TextField,
} from '../../shared/ui';
import {
  Category,
  Expense,
  ExpenseInput,
  ReceiptScan,
  ExpensePage,
  SearchParams,
  SortColumn,
  SortOption,
  SplitInput,
  SplitReceipt,
} from '../../core/models';
import { nextSort, sortArrow } from '../../core/sorting';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { I18nService } from '../../core/i18n/i18n.service';

@Component({
  selector: 'app-expenses',
  imports: [
    ButtonDirective, Card, ExpenseForm, ExpenseTable, FormsModule, IconButton, LucideCamera, LucidePlus, LucideScissors,
    MoneyPipe, ReceiptViewer, SearchField, SelectField, SplitForm, TextField, TranslatePipe,
  ],
  templateUrl: './expenses.html',
})
export class ExpensesPage {
  protected readonly i18n = inject(I18nService);
  private readonly api = inject(ExpenseService);
  private readonly queue = inject(OfflineQueueService);
  private readonly confirm = inject(ConfirmService);
  protected readonly X = LucideX;
  protected readonly categoryFilterOptions = computed((): SelectOption<string>[] => {
    this.i18n.lang();
    return [
      { value: '', label: this.i18n.t('All categories') },
      ...this.cats.allNames().map((name) => ({ value: name, label: this.i18n.t(name) })),
    ];
  });
  protected readonly accountFilterOptions = computed((): SelectOption<number | ''>[] => [
    { value: '', label: this.i18n.t('All accounts') },
    ...this.accounts.accounts().map((account) => ({ value: account.id, label: account.name })),
  ]);
  protected readonly pageSize = 10;

  // ----- Filters (each one is a signal) -----
  protected readonly query = signal('');
  protected readonly category = signal<Category | ''>('');
  protected readonly dateFrom = signal('');
  protected readonly dateTo = signal('');
  protected readonly accountId = signal<number | ''>('');
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  protected readonly tag = signal(this.route.snapshot.queryParamMap.get('tag') ?? '');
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
  // The split-receipt form: open or not, and the receipt being edited (null = a new one)
  protected readonly splitOpen = signal(false);
  /** The expense whose receipt is open (null = none). */
  protected readonly viewingReceipt = signal<Expense | null>(null);
  // "Scan a receipt": the photo, what was read from it, and the values for the new expense
  private readonly receipts = inject(ReceiptService);
  protected readonly scanning = signal(false);
  protected readonly scannedFile = signal<File | null>(null);
  protected readonly scan = signal<ReceiptScan | null>(null);
  protected readonly draft = signal<Partial<ExpenseInput> | null>(null);
  protected readonly editingSplit = signal<SplitReceipt | null>(null);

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
    return this.i18n.t('{first}–{last} of {total}', { first, last, total: result.total });
  });

  protected readonly pageTotal = computed(() =>
    (this.result()?.items ?? []).reduce((sum, expense) => sum + expense.amount, 0),
  );

  constructor() {
    // The phone menu's ➕ opens /expenses?add=1: open the form, then take "add" off the address
    // (so the ➕ works again next time, also when this page is already open)
    this.route.queryParamMap.pipe(takeUntilDestroyed()).subscribe((params) => {
      if (params.get('add') !== '1') return;
      this.openAdd();
      // The form is below the filters: bring it into view and put the cursor in the amount box
      setTimeout(() => {
        const form = document.querySelector('app-expense-form');
        form?.scrollIntoView({ block: 'center', behavior: 'smooth' });
        form?.querySelector<HTMLInputElement>('input')?.focus({ preventScroll: true });
      });
      void this.router.navigate([], { queryParams: { add: null }, queryParamsHandling: 'merge', replaceUrl: true });
    });
    // Expenses added offline were just sent: load the page again
    effect(() => {
      if (this.queue.syncedVersion()) this.reloadCount.update((n) => n + 1);
    });
    // An expense was added (or undone) with Quick add: load the list again
    const quickAdd = inject(QuickAddService);
    effect(() => {
      if (quickAdd.changed()) untracked(() => this.reloadCount.update((n) => n + 1));
    });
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
    this.closeSplit();
    this.editing.set(null);
    this.message.set('');
    this.formOpen.set(true);
  }

  edit(expense: Expense): void {
    if (expense.split_id) {
      this.editSplit(expense.split_id); // a part of a receipt: edit the whole receipt
      return;
    }
    this.closeSplit();
    this.editing.set(expense);
    this.message.set('');
    this.formOpen.set(true);
  }

  closeForm(): void {
    this.formOpen.set(false);
    this.editing.set(null);
    this.scannedFile.set(null);
    this.scan.set(null);
    this.draft.set(null);
  }

  save(data: ExpenseInput): void {
    const editing = this.editing();
    const photo = editing ? null : this.scannedFile();
    const request = editing ? this.api.update(editing.id, data) : this.queue.createOrKeep(data);
    this.saving.set(true);
    request.subscribe({
      next: (expense) => {
        if (!expense) {
          // No network: kept on this device (a scanned photo is not kept: attach it later)
          this.message.set(
            this.i18n.t('No network: the expense is kept on this device and sent when you are back online.'),
          );
          this.saving.set(false);
          this.closeForm();
          return;
        }
        this.message.set(this.i18n.t(editing ? 'Updated expense #{id}.' : 'Added expense #{id}.', { id: expense.id }));
        this.saving.set(false);
        this.closeForm();
        this.reloadCount.update((n) => n + 1);
        if (photo) {
          // A scanned receipt is attached to the new expense
          this.receipts.upload(expense.id, photo).subscribe({
            next: () => {
              this.message.set(this.i18n.t('Added expense #{id} with its receipt.', { id: expense.id }));
              this.reloadCount.update((n) => n + 1);
            },
            error: (err) =>
              this.error.set(this.i18n.t('The expense was saved, but not the receipt: {error}', { error: errorMessage(err) })),
          });
        }
      },
      error: (err) => {
        this.error.set(errorMessage(err));
        this.saving.set(false);
      },
    });
  }

  async remove(expense: Expense): Promise<void> {
    if (expense.split_id) {
      void this.removeSplit(expense);
      return;
    }
    const yes = await this.confirm.ask({ title: this.i18n.t('Delete "{name}"?', { name: expense.description }), danger: true });
    if (!yes) {
      return;
    }
    this.api.delete(expense.id).subscribe({
      next: () => {
        this.message.set(this.i18n.t('Deleted "{name}".', { name: expense.description }));
        this.reloadCount.update((n) => n + 1);
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  // ----- One receipt split across categories -----
  openSplit(): void {
    this.closeForm();
    this.editingSplit.set(null);
    this.message.set('');
    this.splitOpen.set(true);
  }

  editSplit(splitId: string): void {
    this.closeForm();
    this.message.set('');
    this.api.getSplit(splitId).subscribe({
      next: (receipt) => {
        this.editingSplit.set(receipt);
        this.splitOpen.set(true);
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  closeSplit(): void {
    this.splitOpen.set(false);
    this.editingSplit.set(null);
  }

  saveSplit(data: SplitInput): void {
    const editing = this.editingSplit();
    const request = editing ? this.api.updateSplit(editing.split_id, data) : this.api.createSplit(data);
    this.saving.set(true);
    request.subscribe({
      next: (receipt) => {
        this.message.set(
          this.i18n.t(editing ? 'Updated "{name}" as {count} expenses.' : 'Saved "{name}" as {count} expenses.', {
            name: receipt.description,
            count: receipt.parts.length,
          }),
        );
        this.saving.set(false);
        this.closeSplit();
        this.reloadCount.update((n) => n + 1);
      },
      error: (err) => {
        this.error.set(errorMessage(err));
        this.saving.set(false);
      },
    });
  }

  private async removeSplit(expense: Expense): Promise<void> {
    const yes = await this.confirm.ask({
      title: this.i18n.t('"{name}" is a split receipt. Delete the whole receipt (every line)?', { name: expense.description }),
      danger: true,
    });
    if (!yes) {
      return;
    }
    this.api.deleteSplit(expense.split_id!).subscribe({
      next: () => {
        this.message.set(this.i18n.t('Deleted the split receipt "{name}".', { name: expense.description }));
        this.closeSplit();
        this.reloadCount.update((n) => n + 1);
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  // ----- Receipt photos -----
  openReceipt(expense: Expense): void {
    this.message.set('');
    this.viewingReceipt.set(expense);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  receiptChanged(): void {
    this.reloadCount.update((n) => n + 1); // the 🧾 / 📎 icons update
  }

  // ----- Scan a receipt: read it, then open the form filled in -----
  scanReceipt(event: Event): void {
    const picker = event.target as HTMLInputElement;
    const file = picker.files?.[0];
    picker.value = '';
    if (!file) {
      return;
    }
    this.closeSplit();
    this.closeForm();
    this.viewingReceipt.set(null);
    this.message.set('');
    this.error.set('');
    this.scanning.set(true);
    this.receipts.read(file).subscribe({
      next: (scan) => {
        this.scanning.set(false);
        this.openScanned(file, scan);
      },
      error: (err) => {
        this.scanning.set(false);
        this.error.set(errorMessage(err));
        if (err.status === 503) {
          this.openScanned(file, null); // can't read it now: type it in, the photo is still kept
        }
      },
    });
  }

  private openScanned(file: File, scan: ReceiptScan | null): void {
    const category = scan && this.categories().includes(scan.category) ? scan.category : 'Other';
    const draft: Partial<ExpenseInput> = { category };
    if (scan?.total) {
      draft.amount = scan.total;
    }
    if (scan?.merchant) {
      draft.description = scan.merchant;
    }
    if (scan?.spent_on) {
      draft.spent_on = scan.spent_on;
    }
    this.editing.set(null);
    this.scannedFile.set(file);
    this.scan.set(scan);
    this.draft.set(draft);
    this.formOpen.set(true);
  }

  /** "amount, shop, date" (what the receipt scan found), in the current language. */
  protected whatWasRead(scan: ReceiptScan): string {
    const found = [scan.total ? 'amount' : '', scan.merchant ? 'shop' : '', scan.spent_on ? 'date' : '']
      .filter(Boolean)
      .map((word) => this.i18n.t(word));
    return found.length ? found.join(this.i18n.rtl() ? '، ' : ', ') : this.i18n.t('nothing could be read');
  }
}
