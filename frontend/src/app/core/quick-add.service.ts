import { Injectable, signal } from '@angular/core';

/**
 * Connects the quick-add sheet with the pages:
 * - any button can open the sheet (`open()`),
 * - pages that show expenses reload when `changed` goes up (an expense was added or undone).
 */
@Injectable({ providedIn: 'root' })
export class QuickAddService {
  /** Goes up each time someone asks to open the sheet. */
  readonly openRequests = signal(0);
  /** Goes up each time expenses changed outside the page: added here, or an Undo (add undone, delete undone). */
  readonly changed = signal(0);

  open(): void {
    this.openRequests.update((n) => n + 1);
  }

  notifyChanged(): void {
    this.changed.update((n) => n + 1);
  }
}
