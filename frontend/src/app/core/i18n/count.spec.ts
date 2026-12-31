import { countText } from './count';

describe('countText', () => {
  it('counts in English', () => {
    expect([0, 1, 2].map((n) => countText(n, 'expense'))).toEqual(['0 expenses', '1 expense', '2 expenses']);
  });

  it('uses the right Arabic form for each number', () => {
    expect([0, 1, 2, 3, 10, 11, 99, 100].map((n) => countText(n, 'month', 'ar'))).toEqual([
      '0 شهر', 'شهر واحد', 'شهران', '3 أشهر', '10 أشهر', '11 شهراً', '99 شهراً', '100 شهر',
    ]);
  });
});
