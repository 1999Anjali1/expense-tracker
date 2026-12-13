import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import { AuthService } from './auth.service';
import { formatMoney } from './charts';
import { Currency } from './models';
import { MoneyPipe } from './money.pipe';

describe('money', () => {
  it('formats with or without the currency code', () => {
    expect(formatMoney(1234.5, 'INR')).toBe('INR 1,234.50');
    expect(formatMoney(1234.5, 'USD', false)).toBe('1,234.50');
  });

  it('follows the user\'s currency as soon as it changes', () => {
    const currency = signal<Currency>('QAR');
    TestBed.configureTestingModule({
      providers: [MoneyPipe, { provide: AuthService, useValue: { currency } }],
    });
    const pipe = TestBed.inject(MoneyPipe);
    expect(pipe.transform(10)).toBe('QAR 10.00');
    currency.set('EUR');
    expect(pipe.transform(10)).toBe('EUR 10.00');
    expect(pipe.transform(null, false)).toBe('0.00');
  });
});
