import { Component, inject, signal } from '@angular/core';
import { FormBuilder, FormsModule, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';

import { InstallApp } from '../../components/install-app/install-app';
import { errorMessage } from '../../core/api-error';
import { AuthService } from '../../core/auth.service';
import { DEMO } from '../../core/demo';
import { safeReturnUrl } from '../../core/return-url';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { I18nService } from '../../core/i18n/i18n.service';
import { ButtonDirective } from '../../shared/ui/button';

@Component({
  selector: 'app-login',
  imports: [ButtonDirective, FormsModule, InstallApp, ReactiveFormsModule, RouterLink, TranslatePipe],
  templateUrl: './login.html',
  styleUrl: '../auth-page.css',
})
export class LoginPage {
  protected readonly i18n = inject(I18nService);
  protected readonly demo = DEMO;
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);

  protected readonly form = inject(FormBuilder).nonNullable.group({
    email: ['', [Validators.required, Validators.email]],
    password: ['', Validators.required],
  });
  protected readonly loading = signal(false);
  /** Set when the password was right but a code from the authenticator app is needed. */
  protected readonly challenge = signal<string | null>(null);
  protected readonly code = signal('');
  protected readonly error = signal('');

  submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    this.loading.set(true);
    this.error.set('');
    const { email, password } = this.form.getRawValue();
    this.auth.login(email, password).subscribe({
      next: (result) => {
        if (result.twoFactor) {
          this.challenge.set(result.challenge); // show the code step
          this.loading.set(false);
        } else {
          this.goOn();
        }
      },
      error: (err) => {
        this.error.set(errorMessage(err));
        this.loading.set(false);
      },
    });
  }

  /** The demo logins are public: everybody who tries the app shares them. */
  tryDemo(email: string): void {
    this.form.setValue({ email, password: DEMO.password });
    this.submit();
  }

  submitCode(): void {
    const challenge = this.challenge();
    if (!challenge || this.code().trim().length < 6) {
      this.error.set(this.i18n.t('Enter the 6-digit code from your app, or a backup code.'));
      return;
    }
    this.loading.set(true);
    this.error.set('');
    this.auth.loginWithCode(challenge, this.code().trim()).subscribe({
      next: () => this.goOn(),
      error: (err) => {
        this.error.set(errorMessage(err));
        this.loading.set(false);
        if (err?.error?.detail?.includes('start again')) this.startAgain();
      },
    });
  }

  startAgain(): void {
    this.challenge.set(null);
    this.code.set('');
  }

  private goOn(): void {
    this.router.navigateByUrl(safeReturnUrl(this.route.snapshot.queryParamMap.get('returnUrl')));
  }
}
