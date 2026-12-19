import { Injectable, signal } from '@angular/core';

export interface ConfirmOptions {
  title: string;
  message?: string;
  confirmText?: string; // default "Delete" when danger, else "Confirm"
  cancelText?: string; // default "Cancel"
  danger?: boolean; // red button: for deleting
}

interface OpenConfirm extends ConfirmOptions {
  resolve: (answer: boolean) => void;
}

/**
 * A styled, translatable replacement for the browser's confirm():
 *   if (await this.confirm.ask({ title: 'Delete "Taxi"?', danger: true })) { … }
 * <app-confirm-dialog /> (in app.html) shows it.
 */
@Injectable({ providedIn: 'root' })
export class ConfirmService {
  readonly current = signal<OpenConfirm | null>(null);

  ask(options: ConfirmOptions): Promise<boolean> {
    this.current()?.resolve(false); // only one at a time
    return new Promise((resolve) => this.current.set({ ...options, resolve }));
  }

  answer(answer: boolean): void {
    const open = this.current();
    this.current.set(null);
    open?.resolve(answer);
  }
}
