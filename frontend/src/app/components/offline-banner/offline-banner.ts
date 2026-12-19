import { Component, inject, signal } from '@angular/core';
import { SwUpdate } from '@angular/service-worker';

import { AuthService } from '../../core/auth.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { ConnectionService } from '../../core/offline/connection.service';
import { OfflineQueueService } from '../../core/offline/offline-queue.service';

/** Offline notice, expenses waiting to be sent, and "a new version is ready". */
@Component({
  selector: 'app-offline-banner',
  imports: [TranslatePipe],
  templateUrl: './offline-banner.html',
  styleUrl: './offline-banner.css',
})
export class OfflineBanner {
  protected readonly connection = inject(ConnectionService);
  protected readonly auth = inject(AuthService);
  protected readonly queue = inject(OfflineQueueService);
  protected readonly updateReady = signal(false);

  constructor() {
    // Only when the service worker runs (the production build)
    const updates = inject(SwUpdate, { optional: true });
    if (updates?.isEnabled) {
      updates.versionUpdates.subscribe((event) => {
        if (event.type === 'VERSION_READY') this.updateReady.set(true);
      });
    }
  }

  protected names(): string {
    return this.queue
      .pending()
      .map((item) => item.data.description)
      .join(', ');
  }

  protected sendNow(): void {
    this.queue.sync().subscribe();
  }

  protected reload(): void {
    location.reload();
  }
}
