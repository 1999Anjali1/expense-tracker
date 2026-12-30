import { DatePipe } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import {
  AbstractControl,
  FormBuilder,
  FormsModule,
  ReactiveFormsModule,
  ValidationErrors,
  Validators,
} from '@angular/forms';
import { RouterLink } from '@angular/router';

import { InstallApp } from '../../components/install-app/install-app';
import { errorMessage } from '../../core/api-error';
import { AuthService } from '../../core/auth.service';
import { BackupService } from '../../core/backup.service';
import { ThemeChoice, ThemeService } from '../../core/theme.service';
import { downloadBlob } from '../../core/report.service';
import { describeDevice } from '../../core/device';
import { Currency, Session, TwoFactorSetup } from '../../core/models';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { I18nService } from '../../core/i18n/i18n.service';
import { PageHeader } from '../../shared/ui';

/** Form-level check: the new password and its confirmation must be the same. */
function newPasswordsMatch(group: AbstractControl): ValidationErrors | null {
  return group.get('new_password')?.value === group.get('confirm')?.value
    ? null
    : { passwordsDiffer: true };
}

@Component({
  selector: 'app-settings',
  imports: [PageHeader, DatePipe, FormsModule, InstallApp, ReactiveFormsModule, RouterLink, TranslatePipe],
  templateUrl: './settings.html',
  styleUrl: './settings.css',
})
export class SettingsPage implements OnInit {
  protected readonly i18n = inject(I18nService);
  protected readonly auth = inject(AuthService);
  private readonly fb = inject(FormBuilder).nonNullable;

  // ---- Appearance ----
  protected readonly themes = inject(ThemeService);
  protected readonly themeOptions: { value: ThemeChoice; label: string }[] = [
    { value: 'system', label: '🖥 System' },
    { value: 'light', label: '☀️ Light' },
    { value: 'dark', label: '🌙 Dark' },
  ];

  // ---- Backup ----
  private readonly backups = inject(BackupService);
  protected readonly backupMessage = signal('');
  protected readonly backupError = signal('');
  protected readonly restoring = signal(false);
  protected readonly restoreFile = signal<File | null>(null);
  protected readonly restorePassword = signal('');
  protected readonly restoreSure = signal(false);

  // ---- Currency ----
  protected readonly currencies = signal<Currency[]>([]);
  protected readonly currencyMessage = signal('');

  // ---- Sessions (logged-in browsers and devices) ----
  protected readonly describeDevice = describeDevice;
  protected readonly sessions = signal<Session[]>([]);
  protected readonly sessionMessage = signal('');

  // ---- Email ----
  protected readonly emailMessage = signal('');
  protected readonly emailError = signal('');
  protected readonly testing = signal(false);

  // ---- Password ----
  protected readonly passwordForm = this.fb.group(
    {
      current_password: ['', Validators.required],
      new_password: ['', [Validators.required, Validators.minLength(8)]],
      confirm: ['', Validators.required],
    },
    { validators: newPasswordsMatch },
  );
  protected readonly passwordSaving = signal(false);
  protected readonly passwordMessage = signal('');
  protected readonly passwordError = signal('');

  // ---- Two-factor login ----
  protected readonly tfSetup = signal<TwoFactorSetup | null>(null);
  protected readonly tfCode = signal('');
  protected readonly tfPassword = signal('');
  protected readonly backupCodes = signal<string[] | null>(null);
  protected readonly codesLeft = signal<number | null>(null);
  protected readonly tfMessage = signal('');
  protected readonly tfError = signal('');

  // ---- Delete account ----
  protected readonly deleteForm = this.fb.group({
    password: ['', Validators.required],
    confirmText: ['', [Validators.required, Validators.pattern(/^DELETE$/)]],
  });
  protected readonly deleting = signal(false);
  protected readonly deleteError = signal('');

  ngOnInit(): void {
    this.auth.currencies().subscribe((list) => this.currencies.set(list));
    this.loadSessions();
    if (this.auth.user()?.totp_enabled) this.loadCodesLeft();
  }

  private loadCodesLeft(): void {
    this.auth.backupCodesLeft().subscribe((left) => this.codesLeft.set(left));
  }

  private tfReset(message = ''): void {
    this.tfCode.set('');
    this.tfPassword.set('');
    this.tfError.set('');
    this.tfMessage.set(message);
  }

  startTwoFactor(): void {
    this.tfReset();
    this.backupCodes.set(null);
    this.auth.setUpTwoFactor().subscribe({
      next: (setup) => this.tfSetup.set(setup),
      error: (err) => this.tfError.set(errorMessage(err)),
    });
  }

  confirmTwoFactor(): void {
    this.auth.enableTwoFactor(this.tfCode().trim()).subscribe({
      next: (codes) => {
        this.tfSetup.set(null);
        this.backupCodes.set(codes);
        this.codesLeft.set(codes.length);
        this.tfReset(this.i18n.t('Two-factor login is on.'));
      },
      error: (err) => this.tfError.set(errorMessage(err)),
    });
  }

  regenerateCodes(): void {
    this.auth.newBackupCodes(this.tfCode().trim()).subscribe({
      next: (codes) => {
        this.backupCodes.set(codes);
        this.codesLeft.set(codes.length);
        this.tfReset(this.i18n.t('New backup codes made. The old ones no longer work.'));
      },
      error: (err) => this.tfError.set(errorMessage(err)),
    });
  }

  turnOffTwoFactor(): void {
    this.auth.disableTwoFactor(this.tfPassword(), this.tfCode().trim()).subscribe({
      next: () => {
        this.backupCodes.set(null);
        this.codesLeft.set(null);
        this.tfReset(this.i18n.t('Two-factor login is off.'));
      },
      error: (err) => this.tfError.set(errorMessage(err)),
    });
  }

  /** Save the backup codes as a text file to keep somewhere safe. */
  downloadCodes(): void {
    const codes = this.backupCodes() ?? [];
    const text = ['Smart Expense Tracker - backup codes', 'Each code works once.', '', ...codes].join('\n');
    const url = URL.createObjectURL(new Blob([text], { type: 'text/plain' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = 'expense-tracker-backup-codes.txt';
    link.click();
    URL.revokeObjectURL(url);
  }

  loadSessions(): void {
    this.auth.sessions().subscribe({
      next: (list) => this.sessions.set(list),
      error: (err) => this.sessionMessage.set(errorMessage(err)),
    });
  }

  endSession(session: Session): void {
    this.auth.endSession(session.id).subscribe({
      next: () => {
        this.sessionMessage.set(this.i18n.t('{device} was logged out.', { device: describeDevice(session.user_agent) }));
        this.loadSessions();
      },
      error: (err) => this.sessionMessage.set(errorMessage(err)),
    });
  }

  logoutEverywhere(): void {
    if (!confirm(this.i18n.t('Log out on every browser and device, including this one?'))) {
      return;
    }
    this.auth.logoutEverywhere().subscribe({
      error: (err) => this.sessionMessage.set(errorMessage(err)),
    });
  }

  changeCurrency(currency: Currency): void {
    this.currencyMessage.set('');
    this.auth.setCurrency(currency).subscribe({
      next: () => this.currencyMessage.set(this.i18n.t('Amounts are now shown in {currency}.', { currency })),
      error: (err) => this.currencyMessage.set(errorMessage(err)),
    });
  }

  setBillReminders(on: boolean): void {
    this.emailMessage.set('');
    this.emailError.set('');
    this.auth.setBillReminders(on).subscribe({
      next: () => this.emailMessage.set(this.i18n.t(on ? 'Bill reminders are on.' : 'Bill reminders are off.')),
      error: (err) => this.emailError.set(errorMessage(err)),
    });
  }

  sendTestEmail(): void {
    this.testing.set(true);
    this.emailMessage.set('');
    this.emailError.set('');
    this.auth.sendTestEmail().subscribe({
      next: (result) => {
        this.emailMessage.set(result.detail);
        this.testing.set(false);
      },
      error: (err) => {
        this.emailError.set(errorMessage(err));
        this.testing.set(false);
      },
    });
  }

  changePassword(): void {
    if (this.passwordForm.invalid) {
      this.passwordForm.markAllAsTouched();
      return;
    }
    const { current_password, new_password } = this.passwordForm.getRawValue();
    this.passwordSaving.set(true);
    this.passwordMessage.set('');
    this.passwordError.set('');
    this.auth.changePassword(current_password, new_password).subscribe({
      next: () => {
        this.passwordMessage.set(this.i18n.t('Password changed. Your other devices were logged out.'));
        this.loadSessions();
        this.passwordForm.reset();
        this.passwordSaving.set(false);
      },
      error: (err) => {
        this.passwordError.set(errorMessage(err));
        this.passwordSaving.set(false);
      },
    });
  }

  deleteAccount(): void {
    if (this.deleteForm.invalid) {
      this.deleteForm.markAllAsTouched();
      return;
    }
    if (!confirm(this.i18n.t('Delete your account and ALL your data? This cannot be undone.'))) {
      return;
    }
    this.deleting.set(true);
    this.deleteError.set('');
    this.auth.deleteAccount(this.deleteForm.getRawValue().password).subscribe({
      // on success the service logs out and goes to the login page
      error: (err) => {
        this.deleteError.set(errorMessage(err));
        this.deleting.set(false);
      },
    });
  }

  // ----- Backup -----
  downloadBackup(): void {
    this.backupError.set('');
    this.backups.download().subscribe({
      next: (blob) => {
        downloadBlob(blob, `expense-tracker-backup-${new Date().toISOString().slice(0, 10)}.json`);
        this.backupMessage.set(this.i18n.t('Backup downloaded. Keep the file somewhere safe: it has all your data.'));
      },
      error: (err) => this.backupError.set(errorMessage(err)),
    });
  }

  chooseBackup(event: Event): void {
    this.restoreFile.set((event.target as HTMLInputElement).files?.[0] ?? null);
  }

  restoreBackup(): void {
    const file = this.restoreFile();
    if (!file || !this.restorePassword() || !this.restoreSure()) {
      return;
    }
    this.restoring.set(true);
    this.backupError.set('');
    this.backups.restore(file, this.restorePassword()).subscribe({
      next: (result) => {
        this.restoring.set(false);
        this.restorePassword.set('');
        this.restoreSure.set(false);
        this.backupMessage.set(
          this.i18n.t('Restored {expenses} expenses, {income} income, {accounts} accounts, {goals} goals and {loans} loans.', {
            expenses: result.expenses,
            income: result.income,
            accounts: result.accounts,
            goals: result.goals,
            loans: result.loans,
          }) +
            (result.receipts_removed
              ? ' ' + this.i18n.t('{count} receipt photo(s) were removed (photos are not in backups).', { count: result.receipts_removed })
              : ''),
        );
        this.auth.loadUser().subscribe(); // the currency may have changed
      },
      error: (err) => {
        this.restoring.set(false);
        this.backupError.set(errorMessage(err));
      },
    });
  }
}
