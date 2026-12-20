import { Component, signal } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { LucidePencil } from '@lucide/angular';

import { Badge } from './badge';
import { ButtonDirective } from './button';
import { ConfirmDialog } from './confirm-dialog';
import { ConfirmService } from './confirm.service';
import { IconButton } from './icon-button';
import { SearchField } from './search-field';
import { SelectField, SelectOption } from './select-field';
import { TextField } from './text-field';

@Component({
  imports: [ReactiveFormsModule, TextField, SelectField, SearchField, ButtonDirective, IconButton, Badge],
  template: `
    <app-text-field label="Description" [formControl]="description" [error]="error()" />
    <app-text-field label="Amount" type="number" [formControl]="amount" />
    <app-select-field label="Account" [options]="accounts" [formControl]="account" />
    <app-search-field placeholder="Search description..." [formControl]="search" />
    <button appButton variant="danger" size="sm" id="danger">Delete</button>
    <button appIconButton [icon]="Pencil" label="Edit" (click)="clicks = clicks + 1"></button>
    <app-badge [color]="'#e67e22'" dot>Food</app-badge>
  `,
})
class Host {
  readonly Pencil = LucidePencil;
  readonly description = new FormControl('Karak tea');
  readonly amount = new FormControl<number | null>(12.5);
  readonly account = new FormControl<number | null>(2);
  readonly search = new FormControl('');
  readonly error = signal('');
  readonly accounts: SelectOption<number | null>[] = [
    { value: null, label: 'No account' },
    { value: 1, label: 'Cash' },
    { value: 2, label: 'QNB card' },
  ];
  clicks = 0;
}

describe('Shared UI components', () => {
  let fixture: ComponentFixture<Host>;
  let host: Host;
  const el = () => fixture.nativeElement as HTMLElement;
  /** The control whose <label> has this text: the same way users and the browser tests find it. */
  const byLabel = <T extends HTMLElement>(text: string): T => {
    const label = [...el().querySelectorAll('label')].find((l) => l.textContent?.trim() === text)!;
    return el().querySelector(`#${label.htmlFor}`) as T;
  };
  const type = (input: HTMLInputElement, text: string) => {
    input.value = text;
    input.dispatchEvent(new Event('input'));
  };

  beforeEach(async () => {
    fixture = TestBed.createComponent(Host);
    host = fixture.componentInstance;
    await fixture.whenStable();
  });

  describe('text field', () => {
    it('links its label to the input and shows the form value', () => {
      expect(byLabel<HTMLInputElement>('Description').value).toBe('Karak tea');
    });

    it('typing updates the form control', () => {
      type(byLabel('Description'), 'Taxi');
      expect(host.description.value).toBe('Taxi');
    });

    it('setting the form control updates the input', async () => {
      host.description.setValue('Lulu groceries');
      await fixture.whenStable();
      expect(byLabel<HTMLInputElement>('Description').value).toBe('Lulu groceries');
    });

    it('a number field gives numbers to the form, and null when empty', () => {
      type(byLabel('Amount'), '7.25');
      expect(host.amount.value).toBe(7.25);
      type(byLabel('Amount'), '');
      expect(host.amount.value).toBeNull();
    });

    it('follows disable() of the form control', async () => {
      host.description.disable();
      await fixture.whenStable();
      expect(byLabel<HTMLInputElement>('Description').disabled).toBe(true);
    });

    it('marks the control touched on blur (so errors can show after leaving the field)', () => {
      byLabel('Description').dispatchEvent(new Event('blur'));
      expect(host.description.touched).toBe(true);
    });

    it('shows an error that screen readers connect to the input', async () => {
      host.error.set('A description is required.');
      await fixture.whenStable();
      const input = byLabel<HTMLInputElement>('Description');
      expect(input.getAttribute('aria-invalid')).toBe('true');
      expect(el().querySelector(`#${input.getAttribute('aria-describedby')}`)?.textContent).toContain(
        'A description is required.',
      );
    });
  });

  describe('select field', () => {
    it('selects the option of the form value (numbers, not only text)', () => {
      const select = byLabel<HTMLSelectElement>('Account');
      expect(select.selectedOptions[0].textContent?.trim()).toBe('QNB card');
    });

    it('choosing an option gives its real value to the form (a number, not text), including null', () => {
      const select = byLabel<HTMLSelectElement>('Account');
      select.value = '1';
      select.dispatchEvent(new Event('change'));
      expect(host.account.value).toBe(1);
      select.value = '';
      select.dispatchEvent(new Event('change'));
      expect(host.account.value).toBeNull();
    });

    it('the HTML option values are the real values (useful for autofill and tests)', () => {
      const values = [...byLabel<HTMLSelectElement>('Account').options].map((option) => option.value);
      expect(values).toEqual(['', '1', '2']);
      expect(byLabel<HTMLSelectElement>('Account').value).toBe('2');
    });
  });

  describe('search field', () => {
    const input = () => el().querySelector<HTMLInputElement>('input[type=search]')!;
    const clearButton = () => el().querySelector<HTMLButtonElement>('button[aria-label="Clear search"]');

    it('uses the placeholder as its accessible name', () => {
      expect(input().getAttribute('aria-label')).toBe('Search description...');
    });

    it('shows a clear button only when there is text, and clearing empties the form value', async () => {
      expect(clearButton()).toBeNull();
      type(input(), 'taxi');
      await fixture.whenStable();
      expect(host.search.value).toBe('taxi');
      clearButton()!.click();
      await fixture.whenStable();
      expect(host.search.value).toBe('');
      expect(clearButton()).toBeNull();
    });

    it('Esc clears too', () => {
      type(input(), 'taxi');
      input().dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
      expect(host.search.value).toBe('');
    });
  });

  describe('buttons', () => {
    it('appButton stays a real button and gets the variant styles', () => {
      const button = el().querySelector<HTMLButtonElement>('#danger')!;
      expect(button.tagName).toBe('BUTTON');
      expect(button.className).toContain('bg-danger');
      expect(button.className).toContain('text-[13px]');
    });

    it('an icon button has its label as name and tooltip, and clicks work', () => {
      const button = el().querySelector<HTMLButtonElement>('button[aria-label="Edit"]')!;
      expect(button.title).toBe('Edit');
      expect(button.querySelector('svg')?.getAttribute('aria-hidden')).toBe('true');
      button.click();
      expect(host.clicks).toBe(1);
    });
  });

  it('a coloured badge uses its colour and shows a dot', () => {
    const badge = el().querySelector<HTMLElement>('app-badge')!;
    expect(badge.style.backgroundColor).toContain('color-mix');
    expect(badge.querySelector('span')).not.toBeNull();
    expect(badge.textContent?.trim()).toBe('Food');
  });
});

describe('Confirm dialog', () => {
  let service: ConfirmService;
  let fixture: ComponentFixture<ConfirmDialog>;
  const dialog = () => (fixture.nativeElement as HTMLElement).querySelector('dialog')!;
  const button = (text: string) =>
    [...dialog().querySelectorAll('button')].find((b) => b.textContent?.trim() === text)!;

  beforeEach(async () => {
    // jsdom has no <dialog> methods: give it simple ones
    HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
      this.open = true;
    };
    HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
      this.open = false;
      this.dispatchEvent(new Event('close')); // as browsers do
    };
    fixture = TestBed.createComponent(ConfirmDialog);
    service = TestBed.inject(ConfirmService);
    await fixture.whenStable();
  });

  it('opens with the question and answers true on the red button', async () => {
    const answer = service.ask({ title: 'Delete "Taxi"?', message: 'This cannot be undone.', danger: true });
    await fixture.whenStable();
    expect(dialog().open).toBe(true);
    expect(dialog().textContent).toContain('Delete "Taxi"?');
    button('Delete').click();
    expect(await answer).toBe(true);
    await fixture.whenStable();
    expect(dialog().open).toBe(false);
  });

  it('Cancel answers false', async () => {
    const answer = service.ask({ title: 'Delete?', danger: true });
    await fixture.whenStable();
    button('Cancel').click();
    expect(await answer).toBe(false);
  });

  it('Esc (the browser closes the dialog) answers false', async () => {
    const answer = service.ask({ title: 'Delete?' });
    await fixture.whenStable();
    dialog().close();
    expect(await answer).toBe(false);
    expect(dialog().open).toBe(false);
  });

  it('a new question answers the old one with false', async () => {
    const first = service.ask({ title: 'First?' });
    service.ask({ title: 'Second?' });
    expect(await first).toBe(false);
  });
});
