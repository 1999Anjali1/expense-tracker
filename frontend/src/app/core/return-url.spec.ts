import { safeReturnUrl } from './return-url';

describe('safeReturnUrl', () => {
  it('keeps paths inside the app', () => {
    expect(safeReturnUrl('/household/join?token=abc')).toBe('/household/join?token=abc');
    expect(safeReturnUrl('/expenses')).toBe('/expenses');
  });

  it('refuses other sites and empty values', () => {
    for (const bad of ['https://evil.example', '//evil.example', '/\\evil.example', 'javascript:alert(1)', '', null]) {
      expect(safeReturnUrl(bad)).toBe('/dashboard');
    }
  });
});
