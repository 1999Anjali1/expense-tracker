import { Component, inject } from '@angular/core';
import { RouterLink, RouterOutlet } from '@angular/router';

import { OfflineBanner } from './components/offline-banner/offline-banner';
import { ConfirmDialog } from './shared/ui';
import { AuthService } from './core/auth.service';
import { I18nService } from './core/i18n/i18n.service';
import { ThemeService } from './core/theme.service';
import { TranslatePipe } from './core/i18n/translate.pipe';

@Component({
  selector: 'app-root',
  imports: [RouterLink, RouterOutlet, TranslatePipe, OfflineBanner, ConfirmDialog],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App {
  protected readonly auth = inject(AuthService);
  protected readonly themes = inject(ThemeService); // created here, so the theme applies at once
  protected readonly i18n = inject(I18nService);
}
