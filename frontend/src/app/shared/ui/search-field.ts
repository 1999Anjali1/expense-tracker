import { Component, forwardRef, input } from '@angular/core';
import { NG_VALUE_ACCESSOR } from '@angular/forms';
import { LucideSearch, LucideX } from '@lucide/angular';

import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { FIELD_CLASSES, FormField } from './form-field';

/** <app-search-field placeholder="Search description..." formControlName="search" /> */
@Component({
  selector: 'app-search-field',
  imports: [LucideSearch, LucideX, TranslatePipe],
  providers: [{ provide: NG_VALUE_ACCESSOR, useExisting: forwardRef(() => SearchField), multi: true }],
  host: { class: 'relative block' },
  template: `
    <svg lucideSearch [size]="16"
         class="pointer-events-none absolute start-3 top-1/2 -translate-y-1/2 text-muted"></svg>
    <input
      type="search"
      [class]="classes"
      [value]="value() ?? ''"
      [disabled]="disabled()"
      [attr.placeholder]="placeholder() || null"
      [attr.aria-label]="ariaLabel() || placeholder() || label()"
      (input)="change($any($event.target).value)"
      (keydown.escape)="clear()"
      (blur)="onTouched()"
    />
    @if (value()) {
      <button type="button" (click)="clear()" [attr.aria-label]="'Clear search' | t"
              class="absolute end-2 top-1/2 inline-flex size-7 -translate-y-1/2 cursor-pointer items-center
                     justify-center rounded-md border-0 bg-transparent p-0 text-muted hover:bg-soft hover:text-ink">
        <svg lucideX [size]="15" aria-hidden="true"></svg>
      </button>
    }
  `,
})
export class SearchField extends FormField<string> {
  readonly placeholder = input('');
  // Room for the icons; the browser's own clear button is hidden (we draw our own)
  protected readonly classes =
    FIELD_CLASSES + ' ps-9 pe-9 [&::-webkit-search-cancel-button]:appearance-none';

  protected clear(): void {
    this.change('');
  }
}
