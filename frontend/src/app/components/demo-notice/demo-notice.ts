import { Component, computed, inject } from '@angular/core';
import { Router } from '@angular/router';

import { AuthService } from '../../core/auth.service';
import { isDemo } from '../../core/demo';
import { TranslatePipe } from '../../core/i18n/translate.pipe';

/** Shown on every page of the demo, so nobody types their real expenses into a shared account. */
@Component({
  selector: 'app-demo-notice',
  imports: [TranslatePipe],
  template: `
    @if (show()) {
      <div class="border-b border-line bg-light" role="note">
        <p class="mx-auto my-0 flex max-w-[1350px] flex-wrap items-center gap-x-3 gap-y-1 px-4 py-2 text-sm text-ink-2">
          {{ 'You are in the demo. Everyone can see this data, and it starts again every day.' | t }}
          <button type="button" (click)="register()"
                  class="cursor-pointer border-0 bg-transparent p-0 font-semibold text-accent underline underline-offset-2">
            {{ 'Create your own account' | t }}
          </button>
        </p>
      </div>
    }
  `,
})
export class DemoNotice {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  protected readonly show = computed(() => isDemo(this.auth.user()?.email));

  protected register(): void {
    this.auth.logout();
    void this.router.navigateByUrl('/register');
  }
}
