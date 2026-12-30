import { Component, computed, inject } from '@angular/core';
import { RouterLink, RouterOutlet } from '@angular/router';

import { DemoNotice } from './components/demo-notice/demo-notice';
import { OfflineBanner } from './components/offline-banner/offline-banner';
// Directly, not from 'shared/ui': the barrel would put every UI component (and Angular forms)
// in the first download (-68 kB)
import { ConfirmDialog } from './shared/ui/confirm-dialog';
import { AuthService } from './core/auth.service';
import './core/install.service'; // in the first download, so the browser's install event is not missed
import { I18nService } from './core/i18n/i18n.service';
import { ThemeService } from './core/theme.service';
import { TranslatePipe } from './core/i18n/translate.pipe';

@Component({
  selector: 'app-root',
  imports: [RouterLink, RouterOutlet, TranslatePipe, OfflineBanner, DemoNotice, ConfirmDialog],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App {
  protected readonly auth = inject(AuthService);
  protected readonly themes = inject(ThemeService); // created here, so the theme applies at once
  protected readonly i18n = inject(I18nService);
  protected readonly headerButton =
    'flex size-10 cursor-pointer items-center justify-center rounded-full border-0 bg-transparent p-0 text-muted ' +
    'hover:bg-soft hover:text-ink focus-visible:outline-2 focus-visible:outline-accent';
  /** First letter of the email, for the round avatar. */
  protected readonly initial = computed(() => (this.auth.user()?.email ?? '?').charAt(0).toUpperCase());
}
