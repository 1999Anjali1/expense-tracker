import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';

import { errorMessage } from '../../core/api-error';
import { AuthService } from '../../core/auth.service';
import { HouseholdService } from '../../core/household.service';
import { I18nService } from '../../core/i18n/i18n.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { DayPipe } from '../../core/day.pipe';
import { InvitePreview } from '../../core/models';

/** Opened from the invite email: /household/join?token=... */
@Component({
  selector: 'app-household-join',
  imports: [TranslatePipe, DayPipe, RouterLink],
  templateUrl: './household-join.html',
  styleUrl: '../household/household.css',
})
export class HouseholdJoinPage implements OnInit {
  protected readonly i18n = inject(I18nService);
  private readonly api = inject(HouseholdService);
  private readonly router = inject(Router);
  protected readonly auth = inject(AuthService);

  private readonly token = inject(ActivatedRoute).snapshot.queryParamMap.get('token') ?? '';
  protected readonly preview = signal<InvitePreview | null>(null);
  protected readonly error = signal('');
  protected readonly joining = signal(false);
  protected readonly wrongAccount = computed(() => {
    const preview = this.preview();
    return !!preview && preview.invited_email !== this.auth.user()?.email;
  });

  ngOnInit(): void {
    if (!this.token) {
      this.error.set(this.i18n.t('This page needs the link from the invite email.'));
      return;
    }
    this.api.preview(this.token).subscribe({
      next: (preview) => this.preview.set(preview),
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  join(): void {
    this.joining.set(true);
    this.api.join(this.token).subscribe({
      next: () => this.router.navigate(['/household']),
      error: (err) => {
        this.error.set(errorMessage(err));
        this.joining.set(false);
      },
    });
  }

  /** Log out, then log back in as the invited person; the login page returns here. */
  switchAccount(): void {
    const returnUrl = `/household/join?token=${encodeURIComponent(this.token)}`;
    this.auth.logout();
    this.router.navigate(['/login'], { queryParams: { returnUrl } });
  }
}
