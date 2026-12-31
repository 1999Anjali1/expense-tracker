import { Component, OnInit, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';

import { ACCOUNT_ICONS, AccountService } from '../../core/account.service';
import { errorMessage } from '../../core/api-error';
import { Account, AccountKind, Transfer } from '../../core/models';
import { MoneyPipe } from '../../core/money.pipe';
import { I18nService } from '../../core/i18n/i18n.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { DayPipe } from '../../core/day.pipe';
import { PageHeader } from '../../shared/ui';

function today(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

@Component({
  selector: 'app-accounts',
  imports: [TranslatePipe, DayPipe, PageHeader, MoneyPipe, ReactiveFormsModule],
  templateUrl: './accounts.html',
  styleUrl: './accounts.css',
})
export class AccountsPage implements OnInit {
  protected readonly i18n = inject(I18nService);
  protected readonly api = inject(AccountService);
  private readonly fb = inject(FormBuilder).nonNullable;

  protected readonly icons = ACCOUNT_ICONS;
  protected readonly kinds: AccountKind[] = ['Bank', 'Cash', 'Credit card', 'Savings'];
  protected readonly transfers = signal<Transfer[]>([]);
  protected readonly editing = signal<Account | null>(null);
  protected readonly message = signal('');
  protected readonly error = signal('');

  protected readonly accountForm = this.fb.group({
    name: ['', [Validators.required, Validators.maxLength(40)]],
    kind: ['Bank' as AccountKind, Validators.required],
    opening_balance: [0],
  });

  protected readonly transferForm = this.fb.group({
    from_account_id: [0, Validators.min(1)],
    to_account_id: [0, Validators.min(1)],
    amount: [null as number | null, [Validators.required, Validators.min(0.01)]],
    made_on: [today(), Validators.required],
    note: ['', Validators.maxLength(100)],
  });

  ngOnInit(): void {
    this.reload();
  }

  reload(): void {
    this.api.refresh().subscribe({ error: (err) => this.error.set(errorMessage(err)) });
    this.api.transfers().subscribe((list) => this.transfers.set(list));
  }

  saveAccount(): void {
    if (this.accountForm.invalid) {
      this.accountForm.markAllAsTouched();
      return;
    }
    const data = this.accountForm.getRawValue();
    const editing = this.editing();
    const request = editing ? this.api.update(editing.id, data) : this.api.create(data);
    this.error.set('');
    this.message.set('');
    request.subscribe({
      next: (account) => {
        this.message.set(this.i18n.t(editing ? '"{name}" saved.' : 'Account "{name}" added.', { name: account.name }));
        this.cancelEdit();
        this.reload();
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  edit(account: Account): void {
    this.editing.set(account);
    this.message.set('');
    this.accountForm.setValue({ name: account.name, kind: account.kind, opening_balance: account.opening_balance });
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  cancelEdit(): void {
    this.editing.set(null);
    this.accountForm.reset({ name: '', kind: 'Bank', opening_balance: 0 });
  }

  remove(account: Account): void {
    const note = account.transactions
      ? ' ' + this.i18n.t('Its {count} transaction(s) stay, just without an account; transfers to or from it are deleted.', { count: account.transactions })
      : '';
    if (!confirm(this.i18n.t('Delete "{name}"?', { name: account.name }) + note)) return;
    this.api.delete(account.id).subscribe({
      next: () => {
        this.message.set(this.i18n.t('"{name}" deleted.', { name: account.name }));
        this.reload();
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  sendTransfer(): void {
    this.message.set('');
    const value = this.transferForm.getRawValue();
    if (this.transferForm.invalid || !value.from_account_id || !value.to_account_id) {
      this.transferForm.markAllAsTouched();
      this.error.set(this.i18n.t('Choose both accounts and an amount above 0.'));
      return;
    }
    this.error.set('');
    this.api.transfer({ ...value, amount: value.amount ?? 0, from_account_id: +value.from_account_id, to_account_id: +value.to_account_id }).subscribe({
      next: (transfer) => {
        this.message.set(
          this.i18n.t('Moved to {to} from {from}.', {
            to: this.api.nameOf(transfer.to_account_id),
            from: this.api.nameOf(transfer.from_account_id),
          }),
        );
        this.transferForm.reset({ from_account_id: 0, to_account_id: 0, amount: null, made_on: today(), note: '' });
        this.reload();
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  removeTransfer(transfer: Transfer): void {
    if (!confirm(this.i18n.t('Delete this transfer?'))) return;
    this.api.deleteTransfer(transfer.id).subscribe({
      next: () => this.reload(),
      error: (err) => this.error.set(errorMessage(err)),
    });
  }
}
