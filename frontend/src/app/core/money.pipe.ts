import { Pipe, PipeTransform, inject } from '@angular/core';

import { AuthService } from './auth.service';
import { formatMoney } from './charts';

/**
 * {{ 1234.5 | money }}        -> "QAR 1,234.50" (in the user's chosen currency)
 * {{ 1234.5 | money: false }} -> "1,234.50"     (number only, for table columns)
 *
 * Not "pure", so every amount on screen changes at once when the user picks a new currency.
 * Only the label changes: amounts are not converted.
 */
@Pipe({ name: 'money', pure: false })
export class MoneyPipe implements PipeTransform {
  private readonly auth = inject(AuthService);

  transform(amount: number | null | undefined, withCode = true): string {
    return formatMoney(amount ?? 0, this.auth.currency(), withCode);
  }
}
