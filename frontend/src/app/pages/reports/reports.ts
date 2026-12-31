import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { ChartView } from '../../components/chart-view/chart-view';
import { errorMessage } from '../../core/api-error';
import { MoneyPipe } from '../../core/money.pipe';
import { AuthService } from '../../core/auth.service';
import { shortMonth, trendChartConfig } from '../../core/charts';
import { MonthComparison, YearReport } from '../../core/models';
import { ReportService, changeLabel, downloadBlob } from '../../core/report.service';
import { I18nService } from '../../core/i18n/i18n.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { PageHeader } from '../../shared/ui';

function localDate(date: Date): string {
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

function currentMonth(): string {
  return localDate(new Date()).slice(0, 7);
}

@Component({
  selector: 'app-reports',
  imports: [TranslatePipe, PageHeader, MoneyPipe, FormsModule, ChartView],
  templateUrl: './reports.html',
  styleUrl: './reports.css',
})
export class ReportsPage implements OnInit {
  protected readonly i18n = inject(I18nService);
  private readonly api = inject(ReportService);
  private readonly auth = inject(AuthService);

  protected readonly changeLabel = changeLabel;
  protected readonly thisYear = new Date().getFullYear();
  protected readonly years = Array.from({ length: 6 }, (_, i) => this.thisYear - i);

  protected readonly year = signal(this.thisYear);
  protected readonly report = signal<YearReport | null>(null);
  protected readonly month = signal(currentMonth());
  protected readonly comparison = signal<MonthComparison | null>(null);
  protected readonly dateFrom = signal(`${this.thisYear}-01-01`);
  protected readonly dateTo = signal(localDate(new Date()));
  protected readonly exporting = signal(false);
  protected readonly error = signal('');
  protected readonly exportMessage = signal('');

  /** The same bar chart as the dashboard: spent (blue) next to income (green) per month. */
  protected readonly yearChart = computed(() => {
    const report = this.report();
    if (!report) return null;
    const trend = report.months.map((m) => ({ month: m.month, total: m.spent, income: m.income }));
    return trendChartConfig(trend, null, this.auth.currency(), {
      t: (text) => this.i18n.t(text),
      locale: this.i18n.locale(),
      rtl: this.i18n.rtl(),
    });
  });

  /** "Dec 26", or "ديسمبر 26" in Arabic. */
  monthText(month: string): string {
    return shortMonth(month, this.i18n.lang() === 'ar' ? this.i18n.locale() : 'en-US');
  }

  ngOnInit(): void {
    this.loadYear();
    this.loadComparison();
  }

  loadYear(): void {
    this.api.year(this.year()).subscribe({
      next: (report) => this.report.set(report),
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  loadComparison(): void {
    this.api.compare(this.month()).subscribe({
      next: (result) => this.comparison.set(result),
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  changeYear(year: number): void {
    this.year.set(Number(year));
    this.loadYear();
  }

  changeMonth(month: string): void {
    this.month.set(month || currentMonth());
    this.loadComparison();
  }

  download(): void {
    if (!this.dateFrom() || !this.dateTo() || this.dateFrom() > this.dateTo()) {
      this.exportMessage.set(this.i18n.t('Choose a start date that is on or before the end date.'));
      return;
    }
    this.exporting.set(true);
    this.exportMessage.set('');
    this.api.exportCsv(this.dateFrom(), this.dateTo()).subscribe({
      next: (blob) => {
        downloadBlob(blob, `expenses_${this.dateFrom()}_to_${this.dateTo()}.csv`);
        this.exportMessage.set(this.i18n.t('Downloaded. Open the file in Excel or Numbers.'));
        this.exporting.set(false);
      },
      error: (err) => {
        this.exportMessage.set(errorMessage(err));
        this.exporting.set(false);
      },
    });
  }
}
