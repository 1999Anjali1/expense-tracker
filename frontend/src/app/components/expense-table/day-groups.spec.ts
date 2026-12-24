import { Expense } from '../../core/models';
import { groupByDay } from './day-groups';

const expense = (id: number, spent_on: string, amount: number) => ({ id, spent_on, amount }) as Expense;
const words = { today: 'Today', yesterday: 'Yesterday', locale: 'en-GB' };
const now = new Date(2026, 11, 24, 13, 0);

describe('groupByDay', () => {
  it('makes one group per day, in the same order, with the day total', () => {
    const groups = groupByDay(
      [expense(1, '2026-12-24', 10), expense(2, '2026-12-24', 5.25), expense(3, '2026-12-23', 7), expense(4, '2026-12-21', 1)],
      words,
      now,
    );
    expect(groups.map((g) => g.label)).toEqual(['Today', 'Yesterday', 'Mon 21 Dec']);
    expect(groups[0].total).toBe(15.25);
    expect(groups[0].items.map((e) => e.id)).toEqual([1, 2]);
  });

  it('shows the year for another year, and works oldest first too', () => {
    const groups = groupByDay([expense(1, '2025-12-31', 3), expense(2, '2026-01-01', 4)], words, now);
    expect(groups.map((g) => g.label)).toEqual(['Wed, 31 Dec 2025', 'Thu 1 Jan']);
  });

  it('nothing in, nothing out', () => {
    expect(groupByDay([], words, now)).toEqual([]);
  });
});
