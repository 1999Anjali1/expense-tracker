import { CalendarDay } from './models';

/** "Am I on track this month?": what the dashboard's hero card and pace chart show. */
export interface MonthPace {
  daysInMonth: number;
  /** Day of the month we are on (1–31); the whole month for a month in the past. */
  today: number;
  /** Days left including today (0 when the month is over). */
  daysLeft: number;
  /** Part of the month gone, 0–1. */
  elapsed: number;
  spent: number;
  budget: number | null;
  /** Budget left (never below 0); null without a budget. */
  left: number | null;
  /** About how much can be spent a day for the rest of the month. */
  perDay: number | null;
  /** Spent compared with an even pace, in % of the budget: +7 = 7% ahead of plan (spending faster). */
  aheadPercent: number | null;
  /** Points for the chart, in a 0–100 box (x = day, y = share of the budget or of the spending). */
  line: string;
  ideal: string;
  dot: { x: number; y: number } | null;
}

/**
 * Work out the month's pace from the calendar's daily totals.
 * `now` decides which day "today" is: a past month counts as finished, a future one as not started.
 */
export function monthPace(month: string, days: CalendarDay[], budget: number | null, now = new Date()): MonthPace {
  const [year, mon] = month.split('-').map(Number);
  const daysInMonth = new Date(year, mon, 0).getDate();
  const thisMonth = now.getFullYear() * 12 + now.getMonth();
  const shown = year * 12 + (mon - 1);
  const today = shown < thisMonth ? daysInMonth : shown > thisMonth ? 0 : now.getDate();
  const daysLeft = shown < thisMonth ? 0 : daysInMonth - today + (shown > thisMonth ? 0 : 1);

  // Running total per day, up to today
  const running: number[] = [];
  let total = 0;
  for (let day = 1; day <= today; day++) {
    total += days.find((d) => Number(d.date.slice(8, 10)) === day)?.spent ?? 0;
    running.push(total);
  }
  const spent = Math.round(total * 100) / 100;
  const elapsed = daysInMonth ? today / daysInMonth : 0;

  // The chart's top is the budget, or the spending itself when there is no budget
  const top = Math.max(budget ?? 0, spent, 1);
  const x = (day: number) => round((day / daysInMonth) * 100);
  const y = (amount: number) => round(100 - (Math.min(amount, top) / top) * 100);
  const points = [`0,100`, ...running.map((amount, i) => `${x(i + 1)},${y(amount)}`)];

  const left = budget !== null ? Math.max(budget - spent, 0) : null;
  return {
    daysInMonth,
    today,
    daysLeft,
    elapsed,
    spent,
    budget,
    left,
    perDay: left !== null && daysLeft > 0 ? Math.floor(left / daysLeft) : null,
    aheadPercent: budget ? Math.round(((spent - budget * elapsed) / budget) * 100) : null,
    line: points.join(' '),
    ideal: budget ? `0,100 100,${y(budget)}` : '',
    dot: today ? { x: x(today), y: y(spent) } : null,
  };
}

function round(value: number): number {
  return Math.round(value * 10) / 10;
}
