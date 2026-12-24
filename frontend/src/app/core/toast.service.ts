import { Injectable, signal } from '@angular/core';

export interface Toast {
  text: string;
  /** Set: the message shows an Undo button that runs this. */
  undo?: () => void;
}

/**
 * The short message at the bottom of the screen ("Deleted …  Undo").
 * One at a time: a new message replaces the old one. It goes away after a few seconds.
 */
@Injectable({ providedIn: 'root' })
export class ToastService {
  readonly current = signal<Toast | null>(null);
  private timer: ReturnType<typeof setTimeout> | undefined;

  show(text: string, undo?: () => void): void {
    clearTimeout(this.timer);
    this.current.set({ text, undo });
    // Long enough to read it and press Undo
    this.timer = setTimeout(() => this.current.set(null), undo ? 6000 : 4000);
  }

  /** Undo pressed: run it once and hide the message. */
  undo(): void {
    const undo = this.current()?.undo;
    clearTimeout(this.timer);
    this.current.set(null);
    undo?.();
  }
}
