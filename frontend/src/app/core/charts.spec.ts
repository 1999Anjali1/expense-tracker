import { CATEGORY_COLORS, categoryChartConfig, qar, shortMonth, trendChartConfig } from './charts';

describe('chart helpers', () => {
  it('formats money and months', () => {
    expect(qar(1234.5)).toBe('QAR 1,234.50');
    expect(shortMonth('2026-12')).toBe('Dec 26');
  });

  it('builds the category doughnut with one colour per category', () => {
    const config = categoryChartConfig([
      { category: 'Bills', total: 300, percent: 75 },
      { category: 'Food', total: 100, percent: 25 },
    ]);
    expect(config.type).toBe('doughnut');
    expect(config.data.labels).toEqual(['Bills', 'Food']);
    expect(config.data.datasets[0].data).toEqual([300, 100]);
    expect(config.data.datasets[0].backgroundColor).toEqual([
      CATEGORY_COLORS['Bills'],
      CATEGORY_COLORS['Food'],
    ]);
  });

  it('colours months above the budget red', () => {
    const trend = [
      { month: '2026-11', total: 900, income: 4000 },
      { month: '2026-12', total: 1200, income: 4500 },
    ];
    const colors = trendChartConfig(trend, 1000).data.datasets[0].backgroundColor as string[];
    expect(colors[0]).not.toBe(colors[1]);
    expect(trendChartConfig(trend, null).data.datasets[0].backgroundColor).toEqual([
      '#1f4e79',
      '#1f4e79',
    ]);
  });

  it('shows income as a second, green set of bars', () => {
    const config = trendChartConfig([{ month: '2026-12', total: 100, income: 4500 }], null);
    expect(config.data.datasets.map((d) => d.label)).toEqual(['Spent', 'Income']);
    expect(config.data.datasets[1].data).toEqual([4500]);
  });

  it('can colour custom categories', () => {
    const colors: Record<string, string> = { 'Kids school': '#aa3366' };
    const config = categoryChartConfig([{ category: 'Kids school', total: 50, percent: 100 }], 'QAR', (name) => colors[name]);
    expect(config.data.datasets[0].backgroundColor).toEqual(['#aa3366']);
  });
});
