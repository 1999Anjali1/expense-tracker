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
import { Currency } from '../../core/models';

/** Form-level check: the new password and its confirmation must be the same. */
function newPasswordsMatch(group: AbstractControl): ValidationErrors | null {
  return group.get('new_password')?.value === group.get('confirm')?.value
    ? null
    : { passwordsDiffer: true };
}

@Component({
  selector: 'app-settings',
  imports: [FormsModule, ReactiveFormsModule],
  templateUrl: './settings.html',
  styleUrl: './settings.css',
})
export class SettingsPage implements OnInit {
  protected readonly auth = inject(AuthService);
  private readonly fb = inject(FormBuilder).nonNullable;

  // ---- Currency ----
  protected readonly currencies = signal<Currency[]>([]);
  protected readonly currencyMessage = signal('');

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
  }

  changeCurrency(currency: Currency): void {
    this.currencyMessage.set('');
    this.auth.setCurrency(currency).subscribe({
      next: () => this.currencyMessage.set(`Amounts are now shown in ${currency}.`),
      error: (err) => this.currencyMessage.set(errorMessage(err)),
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
        this.passwordMessage.set('Password changed. Use the new password next time you log in.');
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
