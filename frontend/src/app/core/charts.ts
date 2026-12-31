import { ChartConfiguration } from 'chart.js';

import { CategoryTotal, Currency, TrendMonth } from './models';

/** One fixed colour per category, so a category looks the same in every chart. */
export const CATEGORY_COLORS: Record<string, string> = {
  Food: '#2e86de',
  Transport: '#10ac84',
  Bills: '#6c5ce7',
  Shopping: '#ee5253',
  Health: '#ff9f43',
  Other: '#8395a7',
};

const BLUE = '#2e86de'; // readable on light and dark backgrounds
const RED = '#c62828';
const GREEN = '#2e7d32';

/** 1234.5, 'INR' -> "INR 1,234.50". withCode=false -> "1,234.50" (for table columns). */
export function formatMoney(amount: number, currency: Currency = 'QAR', withCode = true): string {
  const text = amount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return withCode ? `${currency} ${text}` : text;
}

export function qar(amount: number): string {
  return formatMoney(amount, 'QAR');
}

/** Chart texts in the user's language (English stays the default: tests and pages without it). */
export interface ChartLanguage {
  t: (text: string) => string;
  locale: string;
  rtl: boolean;
}
const ENGLISH: ChartLanguage = { t: (text) => text, locale: 'en-US', rtl: false };

/** "2026-12" -> "Dec 26" (or "ديسمبر 26" in Arabic) */
export function shortMonth(month: string, locale = 'en-US'): string {
  const [year, mon] = month.split('-').map(Number);
  const name = new Date(year, mon - 1, 1).toLocaleString(locale, { month: 'short' });
  return `${name} ${String(year).slice(2)}`;
}

/** Doughnut chart: how this month's spending is split between categories. */
export function categoryChartConfig(
  items: CategoryTotal[],
  currency: Currency = 'QAR',
  colorOf: (category: string) => string = (category) => CATEGORY_COLORS[category] ?? '#8395a7',
  lang: ChartLanguage = ENGLISH,
): ChartConfiguration<'doughnut'> {
  return {
    type: 'doughnut',
    data: {
      labels: items.map((item) => lang.t(item.category)), // the colour still comes from the real name
      datasets: [
        {
          data: items.map((item) => item.total),
          backgroundColor: items.map((item) => colorOf(item.category)),
          borderWidth: 2,
        },
      ],
    },
    options: {
      maintainAspectRatio: false,
      cutout: '60%',
      plugins: {
        legend: { position: lang.rtl ? 'left' : 'right', rtl: lang.rtl },
        tooltip: { callbacks: { label: (ctx) => ` ${ctx.label}: ${formatMoney(ctx.parsed, currency)}` } },
      },
    },
  };
}

/** Bar chart per month: spending (red when above the budget) next to income (green). */
export function trendChartConfig(
  trend: TrendMonth[],
  budget: number | null,
  currency: Currency = 'QAR',
  lang: ChartLanguage = ENGLISH,
): ChartConfiguration<'bar'> {
  return {
    type: 'bar',
    data: {
      labels: trend.map((item) => shortMonth(item.month, lang.locale)),
      datasets: [
        {
          label: lang.t('Spent'),
          data: trend.map((item) => item.total),
          backgroundColor: trend.map((item) => (budget && item.total > budget ? RED : BLUE)),
          borderRadius: 4,
        },
        {
          label: lang.t('Income'),
          data: trend.map((item) => item.income),
          backgroundColor: GREEN,
          borderRadius: 4,
        },
      ],
    },
    options: {
      maintainAspectRatio: false,
      plugins: {
        legend: { position: 'bottom', rtl: lang.rtl },
        tooltip: {
          callbacks: { label: (ctx) => ` ${ctx.dataset.label}: ${formatMoney(ctx.parsed.y ?? 0, currency)}` },
        },
      },
      scales: {
        y: { beginAtZero: true, ticks: { callback: (value) => Number(value).toLocaleString('en-US') } },
      },
    },
  };
}

/** Line chart: total still owed, month by month, for each way of paying. */
export function payoffChartConfig(
  lines: { label: string; balances: number[]; color: string }[],
  currency: Currency = 'QAR',
  lang: ChartLanguage = ENGLISH,
): ChartConfiguration<'line'> {
  const longest = Math.max(0, ...lines.map((line) => line.balances.length));
  return {
    type: 'line',
    data: {
      labels: Array.from({ length: longest }, (_, i) => `${lang.t('Month')} ${i + 1}`),
      datasets: lines.map((line) => ({
        label: line.label,
        data: line.balances,
        borderColor: line.color,
        backgroundColor: line.color,
        pointRadius: 0,
        borderWidth: 2,
        tension: 0.2,
      })),
    },
    options: {
      maintainAspectRatio: false,
      interaction: { mode: 'index', intersect: false },
      plugins: {
        legend: { position: 'bottom', rtl: lang.rtl },
        tooltip: {
          callbacks: { label: (ctx) => ` ${ctx.dataset.label}: ${formatMoney(ctx.parsed.y ?? 0, currency)}` },
        },
      },
      scales: {
        x: { ticks: { maxTicksLimit: 12 } },
        y: { beginAtZero: true, ticks: { callback: (value) => Number(value).toLocaleString('en-US') } },
      },
    },
  };
}
