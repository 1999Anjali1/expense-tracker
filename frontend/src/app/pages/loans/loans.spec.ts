import { duration } from './loans';

describe('duration', () => {
  it('says months as years and months', () => {
    expect(duration(1)).toBe('1 month');
    expect(duration(12)).toBe('1 year');
    expect(duration(37)).toBe('3 years 1 month');
    expect(duration(26)).toBe('2 years 2 months');
    expect(duration(0)).toBe('0 months');
  });

  it('says it in Arabic', () => {
    expect(duration(38, 'ar')).toBe('3 سنوات وشهران');
    expect(duration(12, 'ar')).toBe('سنة واحدة');
  });
});
