import { Component, forwardRef, input } from '@angular/core';
import { NG_VALUE_ACCESSOR } from '@angular/forms';

import { FIELD_CLASSES, FormField } from './form-field';

/**
 * <app-text-field label="Description" formControlName="description" />
 * <app-text-field label="Amount" type="number" step="0.01" [error]="amountError()" />
 */
@Component({
  selector: 'app-text-field',
  providers: [{ provide: NG_VALUE_ACCESSOR, useExisting: forwardRef(() => TextField), multi: true }],
  host: { class: 'flex flex-col gap-1' },
  template: `
    @if (label()) {
      <label [for]="fieldId" class="text-[13px] font-semibold text-ink-2">{{ label() }}</label>
    }
    <input
      [id]="fieldId"
      [type]="type()"
      [class]="classes"
      [value]="value() ?? ''"
      [disabled]="disabled()"
      [attr.placeholder]="placeholder() || null"
      [attr.step]="step() || null"
      [attr.min]="min() ?? null"
      [attr.autocomplete]="autocomplete() || null"
      [attr.aria-label]="label() ? null : ariaLabel() || null"
      [attr.aria-invalid]="error() ? 'true' : null"
      [attr.aria-describedby]="error() || hint() ? fieldId + '-help' : null"
      (input)="onInput($event)"
      (blur)="onTouched()"
    />
    @if (error()) {
      <p [id]="fieldId + '-help'" class="m-0 text-xs text-bad" role="alert">{{ error() }}</p>
    } @else if (hint()) {
      <p [id]="fieldId + '-help'" class="m-0 text-xs text-muted">{{ hint() }}</p>
    }
  `,
})
export class TextField extends FormField<string | number> {
  readonly type = input<'text' | 'number' | 'email' | 'password' | 'date' | 'month'>('text');
  readonly placeholder = input('');
  readonly step = input('');
  readonly min = input<string | number | null>(null);
  readonly autocomplete = input('');
  protected readonly classes = FIELD_CLASSES;

  protected onInput(event: Event): void {
    const text = (event.target as HTMLInputElement).value;
    // Like Angular's own number inputs: a number, or null when empty
    this.change(this.type() === 'number' ? (text === '' ? null : Number(text)) : text);
  }
}
