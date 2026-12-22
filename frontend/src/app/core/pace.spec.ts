import { CalendarDay } from './models';
import { monthPace } from './pace';

const day = (date: string, spent: number): CalendarDay => ({ date, spent, expenses: 1, income: 0 });

describe('monthPace', () => {
  const december = [day('2026-12-01', 1000), day('2026-12-05', 2000), day('2026-12-20', 3520), day('2026-12-25', 999)];

  it('in the current month: left, days left including today and a daily amount', () => {
    const pace = monthPace('2026-12', december, 9000, new Date(2026, 11, 21));
    expect(pace.spent).toBe(6520); // the 25th has not happened yet
    expect(pace.left).toBe(2480);
    expect(pace.daysLeft).toBe(11);
    expect(pace.perDay).toBe(225);
    expect(pace.aheadPercent).toBe(5); // 72.4% spent after 67.7% of the month
  });

  it('says when spending is slower than an even pace', () => {
    const pace = monthPace('2026-12', [day('2026-12-02', 1000)], 9000, new Date(2026, 11, 21));
    expect(pace.aheadPercent).toBeLessThan(0);
  });

  it('a past month is finished: no days left, no daily amount', () => {
    const pace = monthPace('2026-11', [day('2026-11-03', 500)], 1000, new Date(2026, 11, 21));
    expect(pace.today).toBe(30);
    expect(pace.daysLeft).toBe(0);
    expect(pace.perDay).toBeNull();
    expect(pace.left).toBe(500);
  });

  it('never shows less than 0 left when over budget', () => {
    const pace = monthPace('2026-12', december, 5000, new Date(2026, 11, 21));
    expect(pace.left).toBe(0);
    expect(pace.perDay).toBe(0);
  });

  it('works without a budget: no left, no plan line', () => {
    const pace = monthPace('2026-12', december, null, new Date(2026, 11, 21));
    expect(pace.left).toBeNull();
    expect(pace.aheadPercent).toBeNull();
    expect(pace.ideal).toBe('');
    expect(pace.dot).toEqual({ x: 67.7, y: 0 }); // the spending itself is the top of the chart
  });

  it('gives chart points from the start of the month to today', () => {
    const pace = monthPace('2026-12', december, 9000, new Date(2026, 11, 3));
    expect(pace.line.split(' ')).toHaveLength(4); // the start + 3 days
    expect(pace.line.startsWith('0,100')).toBe(true);
  });
});
