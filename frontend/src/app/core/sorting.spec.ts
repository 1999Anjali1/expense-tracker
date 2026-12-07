import { nextSort, sortArrow } from './sorting';

describe('nextSort', () => {
  it('starts dates and amounts with the newest / largest first', () => {
    expect(nextSort('description', 'date')).toBe('-date');
    expect(nextSort('-date', 'amount')).toBe('-amount');
  });

  it('starts text columns A to Z', () => {
    expect(nextSort('-date', 'category')).toBe('category');
  });

  it('flips the direction when the same column is clicked again', () => {
    expect(nextSort('-amount', 'amount')).toBe('amount');
    expect(nextSort('amount', 'amount')).toBe('-amount');
  });
});

describe('sortArrow', () => {
  it('shows an arrow only on the sorted column', () => {
    expect(sortArrow('-date', 'date')).toBe('▼');
    expect(sortArrow('amount', 'amount')).toBe('▲');
    expect(sortArrow('amount', 'date')).toBe('');
  });
});
