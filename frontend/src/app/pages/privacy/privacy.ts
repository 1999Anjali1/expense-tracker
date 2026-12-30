import { Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';

import { TextSections } from '../../components/text-sections/text-sections';
import { CONTACT } from '../../core/contact';
import { I18nService } from '../../core/i18n/i18n.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { Card } from '../../shared/ui/card';
import { PageHeader } from '../../shared/ui/page-header';
import { PRIVACY } from './privacy.text';

/** /privacy: open to everybody, also without an account (app stores need a public address). */
@Component({
  selector: 'app-privacy',
  imports: [Card, PageHeader, RouterLink, TextSections, TranslatePipe],
  host: { class: 'mx-auto block max-w-3xl' },
  template: `
    <app-page-header [heading]="'Privacy policy' | t" [text]="'Last updated: 30 December 2026' | t" />
    <app-card>
      <app-text-sections [sections]="sections()" />
      <p class="mt-7 mb-0 flex flex-wrap gap-x-5 gap-y-2 border-t border-line pt-4 text-sm font-semibold">
        <a [href]="'mailto:' + contact.email">{{ contact.email }}</a>
        <a routerLink="/delete-account">{{ 'How to delete your account' | t }}</a>
      </p>
    </app-card>
  `,
})
export class PrivacyPage {
  private readonly i18n = inject(I18nService);
  protected readonly contact = CONTACT;
  protected readonly sections = computed(() => PRIVACY[this.i18n.lang()]);
}
