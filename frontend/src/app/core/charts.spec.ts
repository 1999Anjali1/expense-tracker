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
      '#2e86de',
      '#2e86de',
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

  it('can show the chart texts in Arabic, keeping the colours of the real names', () => {
    const arabic = { t: (text: string) => ({ Food: 'طعام', Spent: 'المصروف' })[text] ?? text, locale: 'ar-QA-u-nu-latn', rtl: true };
    const pie = categoryChartConfig([{ category: 'Food', total: 50, percent: 100 }], 'QAR', undefined, arabic);
    expect(pie.data.labels).toEqual(['طعام']);
    expect(pie.data.datasets[0].backgroundColor).toEqual([CATEGORY_COLORS['Food']]);
    expect(pie.options?.plugins?.legend?.position).toBe('left');
    const bars = trendChartConfig([{ month: '2026-12', total: 100, income: 0 }], null, 'QAR', arabic);
    expect(bars.data.datasets[0].label).toBe('المصروف');
    expect(bars.data.labels).toEqual([shortMonth('2026-12', 'ar-QA-u-nu-latn')]);
    expect(shortMonth('2026-12', 'ar-QA-u-nu-latn')).not.toBe('Dec 26');
  });
});
