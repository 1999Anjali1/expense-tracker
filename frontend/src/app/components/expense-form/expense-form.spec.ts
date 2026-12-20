import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { FormGroup } from '@angular/forms';

import { Expense, ExpenseInput } from '../../core/models';
import { ExpenseForm } from './expense-form';

describe('ExpenseForm with another currency', () => {
  afterEach(() => vi.useRealTimers());

  function setup() {
    TestBed.configureTestingModule({
      imports: [ExpenseForm],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const fixture = TestBed.createComponent(ExpenseForm);
    fixture.componentRef.setInput('categories', ['Food', 'Other']);
    fixture.detectChanges();
    const backend = TestBed.inject(HttpTestingController);
    backend.match(() => true).forEach((r) => r.flush({ accounts: [], net_worth: 0 })); // the accounts list
    // The form is "protected" (only the template uses it); tests reach it this way
    const form = (fixture.componentInstance as any).form as FormGroup;
    const emitted: ExpenseInput[] = [];
    fixture.componentInstance.saved.subscribe((data) => emitted.push(data));
    return { fixture, form, backend, emitted, submit: () => (fixture.componentInstance as any).submit() };
  }

  it('looks up the rate of that day and sends the converted amount', async () => {
    vi.useFakeTimers();
    const { form, backend, emitted, submit } = setup();
    form.patchValue({ amount: 1000, description: 'Dosa in Kochi', spent_on: '2026-12-10' });
    form.get('currency')!.setValue('INR');
    vi.advanceTimersByTime(400); // the lookup waits 300 ms for typing to stop
    const request = backend.expectOne((r) => r.url.endsWith('/rates'));
    expect(request.request.params.get('base')).toBe('INR');
    expect(request.request.params.get('day')).toBe('2026-12-10');
    request.flush({ base: 'INR', quote: 'QAR', day: '2026-12-10', rate: 0.0437 });
    submit();
    expect(emitted[0]).toMatchObject({
      amount: 43.7,
      original_amount: 1000,
      original_currency: 'INR',
      exchange_rate: 0.0437,
    });
  });

  it('your own currency is a normal expense', () => {
    const { form, emitted, submit } = setup();
    form.patchValue({ amount: 12.5, description: 'Karak' });
    submit();
    expect(emitted[0]).toMatchObject({ amount: 12.5, original_currency: null, exchange_rate: null });
  });

  it('editing shows the original amount and keeps your own rate (no lookup)', () => {
    const { fixture, form, backend } = setup();
    const expense: Expense = {
      id: 1, amount: 45, category: 'Food', description: 'Dosa', spent_on: '2026-12-10', account_id: null,
      tags: [], split_id: null, has_receipt: false, original_amount: 1000, original_currency: 'INR', exchange_rate: 0.045,
    };
    fixture.componentRef.setInput('expense', expense);
    fixture.detectChanges();
    expect(form.getRawValue()).toMatchObject({ amount: 1000, currency: 'INR', rate: 0.045 });
    backend.expectNone((r) => r.url.endsWith('/rates'));
  });

  it('cannot be saved without a rate', () => {
    const { form, emitted, submit } = setup();
    form.patchValue({ amount: 10, description: 'x' });
    form.get('currency')!.setValue('USD');
    submit();
    expect(emitted.length).toBe(0);
  });
});
