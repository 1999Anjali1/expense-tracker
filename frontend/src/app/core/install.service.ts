import { Injectable, computed, signal } from '@angular/core';

/** Chrome, Edge and Samsung Internet send this when the app can be installed (not in TypeScript's DOM types). */
export interface InstallPromptEvent extends Event {
  prompt(): Promise<unknown>;
  readonly userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>;
}

/**
 * - installed: this IS the installed app (or it was installed just now)
 * - ready:     the browser can show its own install window
 * - iphone:    Apple has no install window; the user does it from the Share menu
 * - menu:      everything else: the browser's own menu
 */
export type InstallState = 'installed' | 'ready' | 'iphone' | 'menu';

const promptEvent = signal<InstallPromptEvent | null>(null);
const installed = signal(false);

// Listen as soon as this file loads: the browser may send the event before Angular has started
window.addEventListener('beforeinstallprompt', (event) => {
  event.preventDefault(); // no automatic banner: the app has its own button
  promptEvent.set(event as InstallPromptEvent);
});
window.addEventListener('appinstalled', () => {
  installed.set(true);
  promptEvent.set(null);
});

/** iPads say they are a Mac, but a Mac has no touch screen. */
export function isAppleTouch(nav: { userAgent: string; maxTouchPoints: number }): boolean {
  return /iPhone|iPad|iPod/.test(nav.userAgent) || (/Macintosh/.test(nav.userAgent) && nav.maxTouchPoints > 1);
}

function runsAsApp(): boolean {
  const standalone = window.matchMedia?.('(display-mode: standalone)').matches ?? false;
  return standalone || (navigator as Navigator & { standalone?: boolean }).standalone === true;
}

@Injectable({ providedIn: 'root' })
export class InstallService {
  private readonly asApp = runsAsApp();
  private readonly apple = isAppleTouch(navigator);

  readonly state = computed<InstallState>(() => {
    if (this.asApp || installed()) return 'installed';
    if (promptEvent()) return 'ready';
    return this.apple ? 'iphone' : 'menu';
  });

  /** Opens the browser's own install window. The event works once; the browser may send a new one. */
  async install(): Promise<void> {
    const event = promptEvent();
    if (!event) return;
    promptEvent.set(null);
    await event.prompt();
    if ((await event.userChoice).outcome === 'accepted') installed.set(true);
  }
}
