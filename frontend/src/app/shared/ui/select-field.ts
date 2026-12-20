import { Component, computed, forwardRef, input } from '@angular/core';
import { NG_VALUE_ACCESSOR } from '@angular/forms';

import { FIELD_CLASSES, FormField } from './form-field';

export interface SelectOption<T = unknown> {
  value: T;
  label: string;
}

/**
 * <app-select-field label="Category" [options]="categoryOptions()" formControlName="category" />
 * Values can be anything (numbers, null for "none"…), not only text.
 */
@Component({
  selector: 'app-select-field',
  providers: [{ provide: NG_VALUE_ACCESSOR, useExisting: forwardRef(() => SelectField), multi: true }],
  host: { class: 'flex flex-col gap-1' },
  template: `
    @if (label()) {
      <label [for]="fieldId" class="text-[13px] font-semibold text-ink-2">{{ label() }}</label>
    }
    <select
      [id]="fieldId"
      [class]="classes"
      [disabled]="disabled()"
      [attr.aria-label]="label() ? null : ariaLabel() || null"
      [attr.aria-invalid]="error() ? 'true' : null"
      (change)="onSelect($event)"
      (blur)="onTouched()"
    >
      @if (placeholder()) {
        <option [selected]="selectedIndex() === -1" disabled value="">{{ placeholder() }}</option>
      }
      @for (option of options(); track $index) {
        <option [selected]="$index === selectedIndex()" [value]="keyOf(option.value)">{{ option.label }}</option>
      }
    </select>
    @if (error()) {
      <p class="m-0 text-xs text-bad" role="alert">{{ error() }}</p>
    }
  `,
})
export class SelectField<T = unknown> extends FormField<T> {
  readonly options = input<SelectOption<T>[]>([]);
  readonly placeholder = input('');
  protected readonly classes = FIELD_CLASSES + ' cursor-pointer';

  protected readonly selectedIndex = computed(() => {
    const value = this.value();
    return this.options().findIndex((option) => option.value === value);
  });

  /** The real value as text in the HTML (e.g. "INR", "2"), null as "". */
  protected keyOf(value: T): string {
    return value === null || value === undefined ? '' : String(value);
  }

  protected onSelect(event: Event): void {
    const key = (event.target as HTMLSelectElement).value;
    const option = this.options().find((item) => this.keyOf(item.value) === key);
    this.change(option ? option.value : null);
  }
}
