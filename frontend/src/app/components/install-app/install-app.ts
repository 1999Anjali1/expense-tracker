import { Component, inject, input } from '@angular/core';

import { InstallService } from '../../core/install.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { ButtonDirective } from '../../shared/ui/button';

/**
 * "Install app": a real button where the browser allows it, the steps to follow everywhere else.
 * <app-install-app />            every case, with an explanation (Settings)
 * <app-install-app compact />    only what helps right now, else nothing (log in page)
 */
@Component({
  selector: 'app-install-app',
  imports: [ButtonDirective, TranslatePipe],
  host: { class: 'block text-sm leading-relaxed text-ink-2 empty:hidden' },
  template: `
    @switch (installer.state()) {
      @case ('ready') {
        <button appButton type="button" [variant]="compact() ? 'secondary' : 'primary'" [class.w-full]="compact()" (click)="installer.install()">
          <svg viewBox="0 0 24 24" aria-hidden="true" class="size-[18px] fill-none stroke-current stroke-2 [stroke-linecap:round] [stroke-linejoin:round]"><path d="M12 3v12M7 10l5 5 5-5M4 21h16"/></svg>
          {{ 'Install app' | t }}
        </button>
      }
      @case ('iphone') {
        <p class="m-0"><strong class="text-ink">{{ 'Install on iPhone or iPad' | t }}</strong></p>
        <p class="mt-1 mb-0">{{ 'Tap the Share button, then “Add to Home Screen”.' | t }}</p>
      }
      @case ('installed') {
        @if (!compact()) {
          <p class="m-0 font-semibold text-ok">{{ 'The app is installed on this device.' | t }}</p>
        }
      }
      @default {
        @if (!compact()) {
          <p class="m-0">{{ 'Open the menu of your browser and choose “Install app” or “Add to Home screen”.' | t }}</p>
        }
      }
    }
  `,
})
export class InstallApp {
  protected readonly installer = inject(InstallService);
  readonly compact = input(false, { transform: (value: boolean | '') => value === '' || value });
}
