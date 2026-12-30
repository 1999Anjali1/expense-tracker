import { Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';

import { TextSections } from '../../components/text-sections/text-sections';
import { AuthService } from '../../core/auth.service';
import { CONTACT } from '../../core/contact';
import { I18nService } from '../../core/i18n/i18n.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { ButtonDirective } from '../../shared/ui/button';
import { Card } from '../../shared/ui/card';
import { PageHeader } from '../../shared/ui/page-header';
import { DELETE_ACCOUNT } from './delete-account.text';

const DANGER_ZONE = '/settings#delete-account';

/**
 * /delete-account: how to delete an account, open to everybody (app stores need a public address).
 * The deleting itself stays in Settings, where the password is asked again.
 */
@Component({
  selector: 'app-delete-account',
  imports: [ButtonDirective, Card, PageHeader, RouterLink, TextSections, TranslatePipe],
  host: { class: 'mx-auto block max-w-3xl' },
  template: `
    <app-page-header [heading]="'Delete your account' | t"
                     [text]="'You can delete your account and your data at any time.' | t" />
    <app-card>
      <app-text-sections [sections]="text().steps" />
      <p class="mt-5 mb-0">
        @if (auth.isLoggedIn()) {
          <a appButton variant="danger" class="no-underline" routerLink="/settings" fragment="delete-account">{{ 'Go to Delete account in Settings' | t }}</a>
        } @else {
          <a appButton variant="danger" class="no-underline" routerLink="/login" [queryParams]="{ returnUrl: target }">{{ 'Log in to delete my account' | t }}</a>
        }
      </p>
      <app-text-sections class="mt-7 block" [sections]="text().details" />
      <p class="mt-7 mb-0 flex flex-wrap gap-x-5 gap-y-2 border-t border-line pt-4 text-sm font-semibold">
        <a [href]="'mailto:' + contact.email + '?subject=Delete%20my%20Smart%20Expense%20Tracker%20account'">{{ contact.email }}</a>
        <a routerLink="/forgot-password">{{ 'Forgot your password?' | t }}</a>
        <a routerLink="/privacy">{{ 'Privacy policy' | t }}</a>
      </p>
    </app-card>
  `,
})
export class DeleteAccountPage {
  private readonly i18n = inject(I18nService);
  protected readonly auth = inject(AuthService);
  protected readonly contact = CONTACT;
  protected readonly target = DANGER_ZONE;
  protected readonly text = computed(() => DELETE_ACCOUNT[this.i18n.lang()]);
}
