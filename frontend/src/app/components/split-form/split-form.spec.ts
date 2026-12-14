import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { FormArray, FormGroup } from '@angular/forms';

import { SplitInput } from '../../core/models';
import { SplitForm } from './split-form';

describe('SplitForm', () => {
  function setup() {
    TestBed.configureTestingModule({
      imports: [SplitForm],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const fixture = TestBed.createComponent(SplitForm);
    fixture.componentRef.setInput('categories', ['Food', 'Shopping', 'Health', 'Other']);
    fixture.detectChanges();
    // Reach the protected members the template uses
    const form = fixture.componentInstance as unknown as {
      form: FormGroup<any> & { controls: { parts: FormArray } };
      remaining: () => number;
      addPart: () => void;
      fillRest: (i: number) => void;
      submit: () => void;
    };
    const emitted: SplitInput[] = [];
    fixture.componentInstance.saved.subscribe((data) => emitted.push(data));
    return { fixture, form, emitted };
  }

  it('works out what is left, in cents (0.1 + 0.2 = 0.3)', () => {
    const { form } = setup();
    form.form.patchValue({ total: 0.3, parts: [{ category: 'Food', amount: 0.1 }, { category: 'Shopping', amount: 0.2 }] });
    expect(form.remaining()).toBe(0);
    form.form.patchValue({ total: 500, parts: [{ category: 'Food', amount: 300 }, { category: 'Shopping', amount: 150 }] });
    expect(form.remaining()).toBe(50);
  });

  it('adds a line with the rest, and saves only when it adds up', () => {
    const { form, emitted } = setup();
    form.form.patchValue({
      total: 500,
      description: 'Lulu',
      tags: '#Weekly Shop',
      parts: [{ category: 'Food', amount: 300 }, { category: 'Shopping', amount: 150 }],
    });
    form.submit();
    expect(emitted.length).toBe(0); // 50 is not in a line yet

    form.addPart(); // suggests Health (unused) with the 50 left
    expect(form.form.controls.parts.at(2).getRawValue()).toEqual({ category: 'Health', amount: 50 });
    expect(form.remaining()).toBe(0);
    form.submit();
    expect(emitted.length).toBe(1);
    expect(emitted[0].tags).toEqual(['weekly-shop']);
    expect(emitted[0].parts.map((p) => p.amount)).toEqual([300, 150, 50]);
  });

  it('"Add the rest" fills one line, and the same category twice is refused', () => {
    const { form, emitted } = setup();
    form.form.patchValue({ total: 100, description: 'x', parts: [{ category: 'Food', amount: 30 }, { category: 'Food', amount: 10 }] });
    form.fillRest(1);
    expect(form.form.controls.parts.at(1).getRawValue().amount).toBe(70);
    form.submit();
    expect(emitted.length).toBe(0); // Food twice
  });
});
