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

import { errorMessage } from '../../core/api-error';
import { AuthService } from '../../core/auth.service';
import { describeDevice } from '../../core/device';
import { Currency, Session } from '../../core/models';

/** Form-level check: the new password and its confirmation must be the same. */
function newPasswordsMatch(group: AbstractControl): ValidationErrors | null {
  return group.get('new_password')?.value === group.get('confirm')?.value
    ? null
    : { passwordsDiffer: true };
}

@Component({
  selector: 'app-settings',
  imports: [DatePipe, FormsModule, ReactiveFormsModule],
  templateUrl: './settings.html',
  styleUrl: './settings.css',
})
export class SettingsPage implements OnInit {
  protected readonly auth = inject(AuthService);
  private readonly fb = inject(FormBuilder).nonNullable;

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
        this.sessionMessage.set(`${describeDevice(session.user_agent)} was logged out.`);
        this.loadSessions();
      },
      error: (err) => this.sessionMessage.set(errorMessage(err)),
    });
  }

  logoutEverywhere(): void {
    if (!confirm('Log out on every browser and device, including this one?')) {
      return;
    }
    this.auth.logoutEverywhere().subscribe({
      error: (err) => this.sessionMessage.set(errorMessage(err)),
    });
  }

  changeCurrency(currency: Currency): void {
    this.currencyMessage.set('');
    this.auth.setCurrency(currency).subscribe({
      next: () => this.currencyMessage.set(`Amounts are now shown in ${currency}.`),
      error: (err) => this.currencyMessage.set(errorMessage(err)),
    });
  }

  setBillReminders(on: boolean): void {
    this.emailMessage.set('');
    this.emailError.set('');
    this.auth.setBillReminders(on).subscribe({
      next: () => this.emailMessage.set(on ? 'Bill reminders are on.' : 'Bill reminders are off.'),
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
        this.passwordMessage.set('Password changed. Your other devices were logged out.');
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
    if (!confirm('Delete your account and ALL your data? This cannot be undone.')) {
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
}
