import { ChartConfiguration } from 'chart.js';

import { Category, CategoryTotal, MonthTotal } from './models';

/** One fixed colour per category, so a category looks the same in every chart. */
export const CATEGORY_COLORS: Record<Category, string> = {
  Food: '#2e86de',
  Transport: '#10ac84',
  Bills: '#1f4e79',
  Shopping: '#ee5253',
  Health: '#ff9f43',
  Other: '#8395a7',
};

const BLUE = '#1f4e79';
const RED = '#c62828';

export function qar(amount: number): string {
  return 'QAR ' + amount.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

/** "2026-12" -> "Dec 26" */
export function shortMonth(month: string): string {
  const [year, mon] = month.split('-').map(Number);
  const name = new Date(year, mon - 1, 1).toLocaleString('en-US', { month: 'short' });
  return `${name} ${String(year).slice(2)}`;
}

/** Doughnut chart: how this month's spending is split between categories. */
export function categoryChartConfig(items: CategoryTotal[]): ChartConfiguration<'doughnut'> {
  return {
    type: 'doughnut',
    data: {
      labels: items.map((item) => item.category),
      datasets: [
        {
          data: items.map((item) => item.total),
          backgroundColor: items.map((item) => CATEGORY_COLORS[item.category]),
          borderWidth: 2,
        },
      ],
    },
    options: {
      maintainAspectRatio: false,
      cutout: '60%',
      plugins: {
        legend: { position: 'right' },
        tooltip: { callbacks: { label: (ctx) => ` ${ctx.label}: ${qar(ctx.parsed)}` } },
      },
    },
  };
}

/** Bar chart: spending per month. Months above the budget are red. */
export function trendChartConfig(
  trend: MonthTotal[],
  budget: number | null,
): ChartConfiguration<'bar'> {
  return {
    type: 'bar',
    data: {
      labels: trend.map((item) => shortMonth(item.month)),
      datasets: [
        {
          label: 'Spent',
          data: trend.map((item) => item.total),
          backgroundColor: trend.map((item) => (budget && item.total > budget ? RED : BLUE)),
          borderRadius: 4,
        },
      ],
    },
    options: {
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { label: (ctx) => ` ${qar(ctx.parsed.y ?? 0)}` } },
      },
      scales: {
        y: { beginAtZero: true, ticks: { callback: (value) => Number(value).toLocaleString('en-US') } },
      },
    },
  };
}
