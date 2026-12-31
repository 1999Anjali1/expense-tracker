import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';

import { AccountService } from '../../core/account.service';
import { errorMessage } from '../../core/api-error';
import { CategoryService } from '../../core/category.service';
import { ExpenseService } from '../../core/expense.service';
import { ImportService } from '../../core/import.service';
import { Category, CategorySource, ColumnMapping, ImportPreview, ImportRow } from '../../core/models';
import { MoneyPipe } from '../../core/money.pipe';
import { I18nService } from '../../core/i18n/i18n.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { DayPipe } from '../../core/day.pipe';
import { PageHeader } from '../../shared/ui';

/** One row on screen: the server's suggestion plus what the user changed. */
interface EditableRow extends ImportRow {
  selected: boolean;
}

export const DATE_FORMATS = [
  { value: '%d/%m/%Y', label: 'DD/MM/YYYY (13/12/2026)' },
  { value: '%m/%d/%Y', label: 'MM/DD/YYYY (12/13/2026)' },
  { value: '%Y-%m-%d', label: 'YYYY-MM-DD (2026-12-13)' },
  { value: '%d-%m-%Y', label: 'DD-MM-YYYY (13-12-2026)' },
  { value: '%d.%m.%Y', label: 'DD.MM.YYYY (13.12.2026)' },
  { value: '%d/%m/%y', label: 'DD/MM/YY (13/12/26)' },
  { value: '%d %b %Y', label: 'DD Mon YYYY (13 Dec 2026)' },
  { value: '%d-%b-%Y', label: 'DD-Mon-YYYY (13-Dec-2026)' },
  { value: '%d %B %Y', label: 'DD Month YYYY (13 December 2026)' },
  { value: '%b %d, %Y', label: 'Mon DD, YYYY (Dec 13, 2026)' },
  { value: '%Y/%m/%d', label: 'YYYY/MM/DD (2026/12/13)' },
];

const SOURCE_TEXT: Record<CategorySource, string> = {
  learned: 'from your past expenses',
  keyword: 'recognised shop',
  default: 'not recognised',
};

@Component({
  selector: 'app-import',
  imports: [TranslatePipe, DayPipe, PageHeader, FormsModule, MoneyPipe, RouterLink],
  templateUrl: './import.html',
  styleUrl: './import.css',
})
export class ImportPage implements OnInit {
  protected readonly i18n = inject(I18nService);
  private readonly api = inject(ImportService);
  private readonly expenses = inject(ExpenseService);
  protected readonly accounts = inject(AccountService);
  /** Every imported row goes into this account (or none). */
  protected readonly accountId = signal<number | null>(null);

  protected readonly dateFormats = DATE_FORMATS;
  protected readonly sourceText = SOURCE_TEXT;
  protected readonly cats = inject(CategoryService);
  protected readonly categories = this.cats.names;
  protected readonly file = signal<File | null>(null);
  protected readonly preview = signal<ImportPreview | null>(null);
  protected readonly mapping = signal<ColumnMapping | null>(null);
  protected readonly rows = signal<EditableRow[]>([]);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly done = signal('');

  protected readonly selected = computed(() => this.rows().filter((r) => r.selected));
  protected readonly selectedTotal = computed(() => this.selected().reduce((sum, r) => sum + r.amount, 0));
  protected readonly duplicates = computed(() => this.rows().filter((r) => r.duplicate).length);
  protected readonly allSelected = computed(() => this.rows().length > 0 && this.rows().every((r) => r.selected));

  ngOnInit(): void {
    this.accounts.ensureLoaded();
    this.cats.refresh().subscribe();
  }

  chooseFile(input: HTMLInputElement): void {
    const file = input.files?.[0] ?? null;
    input.value = ''; // so choosing the same file again still works
    this.file.set(file);
    this.done.set('');
    if (file) this.read();
  }

  /** Ask the server to read the file (with the user's column choices, if any). */
  read(useMapping = false): void {
    const file = this.file();
    if (!file) return;
    this.busy.set(true);
    this.error.set('');
    this.api.preview(file, useMapping ? (this.mapping() ?? undefined) : undefined).subscribe({
      next: (result) => {
        this.preview.set(result);
        this.mapping.set({ ...result.mapping });
        // duplicates start unticked, so they are not imported twice by accident
        this.rows.set(result.rows.map((row) => ({ ...row, selected: !row.duplicate })));
        this.busy.set(false);
      },
      error: (err) => {
        this.error.set(errorMessage(err));
        this.preview.set(null);
        this.rows.set([]);
        this.busy.set(false);
      },
    });
  }

  /** Change one field of the column choice (empty text = no column). */
  setMapping(field: keyof ColumnMapping, value: string): void {
    const current = this.mapping();
    if (!current) return;
    this.mapping.set({ ...current, [field]: value === '' ? null : value } as ColumnMapping);
  }

  /** "Row 7: could not read the date or amount", as the server says it. */
  rowError(text: string): string {
    const row = /^Row (\d+): could not read the date or amount$/.exec(text);
    return row ? this.i18n.t('Row {number}: could not read the date or amount', { number: row[1] }) : text;
  }

  toggle(row: EditableRow): void {
    this.rows.update((rows) => rows.map((r) => (r === row ? { ...r, selected: !r.selected } : r)));
  }

  toggleAll(): void {
    const value = !this.allSelected();
    this.rows.update((rows) => rows.map((r) => ({ ...r, selected: value })));
  }

  setCategory(row: EditableRow, category: Category): void {
    this.rows.update((rows) => rows.map((r) => (r === row ? { ...r, category } : r)));
  }

  importSelected(): void {
    const items = this.selected().map(({ spent_on, amount, description, category }) => ({
      spent_on,
      amount,
      description,
      category,
      account_id: this.accountId(),
    }));
    if (!items.length) return;
    this.busy.set(true);
    this.api.commit(items).subscribe({
      next: ({ created }) => {
        this.done.set(this.i18n.t(created === 1 ? '1 expense imported.' : '{count} expenses imported.', { count: created }));
        this.preview.set(null);
        this.rows.set([]);
        this.file.set(null);
        this.busy.set(false);
      },
      error: (err) => {
        this.error.set(errorMessage(err));
        this.busy.set(false);
      },
    });
  }
}
