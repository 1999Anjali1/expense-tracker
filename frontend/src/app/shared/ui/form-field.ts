import { Directive, input, signal } from '@angular/core';
import { ControlValueAccessor } from '@angular/forms';

let nextId = 0;

/** Shared classes of every input and select, so all fields look the same. */
export const FIELD_CLASSES =
  'w-full rounded-lg border border-field bg-surface px-3 py-2.5 text-sm text-ink ' +
  'placeholder:text-muted focus:border-accent focus:outline-2 focus:outline-accent/30 ' +
  'disabled:cursor-not-allowed disabled:opacity-60 aria-invalid:border-bad';

/**
 * What every form field shares: a label linked to the input (screen readers and tests find the
 * field by its label), an optional hint and error, and Angular forms support
 * (ControlValueAccessor), so `formControlName` / `[formControl]` work as on a normal input.
 */
@Directive()
export abstract class FormField<T> implements ControlValueAccessor {
  readonly label = input('');
  readonly hint = input('');
  readonly error = input('');
  /** Used as the accessible name when no visible label is wanted. */
  readonly ariaLabel = input('', { alias: 'aria-label' });
  readonly fieldId = `field-${++nextId}`;

  protected readonly value = signal<T | null>(null);
  protected readonly disabled = signal(false);
  private onChange: (value: T | null) => void = () => {};
  protected onTouched: () => void = () => {};

  writeValue(value: T | null): void {
    this.value.set(value);
  }
  registerOnChange(fn: (value: T | null) => void): void {
    this.onChange = fn;
  }
  registerOnTouched(fn: () => void): void {
    this.onTouched = fn;
  }
  setDisabledState(disabled: boolean): void {
    this.disabled.set(disabled);
  }

  /** The user changed the value. */
  protected change(value: T | null): void {
    this.value.set(value);
    this.onChange(value);
  }
}
