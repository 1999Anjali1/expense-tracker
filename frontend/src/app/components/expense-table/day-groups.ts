import { Expense } from '../../core/models';

export interface DayGroup {
  day: string; // "2026-12-21"
  label: string; // "Today", "Yesterday" or "Mon 21 Dec"
  total: number;
  items: Expense[];
}

function isoDay(date: Date): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}

/**
 * Put expenses (already sorted by date) into one group per day, keeping their order.
 * `now` decides which day is "today".
 */
export function groupByDay(
  expenses: Expense[],
  words: { today: string; yesterday: string; locale: string },
  now = new Date(),
): DayGroup[] {
  const today = isoDay(now);
  const yesterday = isoDay(new Date(now.getFullYear(), now.getMonth(), now.getDate() - 1));
  const sameYear = String(now.getFullYear());
  const groups: DayGroup[] = [];
  for (const expense of expenses) {
    const last = groups.at(-1);
    if (last && last.day === expense.spent_on) {
      last.items.push(expense);
      last.total = Math.round((last.total + expense.amount) * 100) / 100;
      continue;
    }
    const [year, month, day] = expense.spent_on.split('-').map(Number);
    const label =
      expense.spent_on === today
        ? words.today
        : expense.spent_on === yesterday
          ? words.yesterday
          : new Date(year, month - 1, day).toLocaleDateString(words.locale, {
              weekday: 'short',
              day: 'numeric',
              month: 'short',
              ...(expense.spent_on.startsWith(sameYear) ? {} : { year: 'numeric' }),
            });
    groups.push({ day: expense.spent_on, label, total: expense.amount, items: [expense] });
  }
  return groups;
}
