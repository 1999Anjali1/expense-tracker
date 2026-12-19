import { Injectable, computed, signal } from '@angular/core';

export type ThemeChoice = 'system' | 'light' | 'dark';
const KEY = 'theme';

/** Read the saved choice; storage can be blocked (private mode), so never let it throw. */
function savedChoice(): ThemeChoice {
  try {
    const value = localStorage.getItem(KEY);
    return value === 'light' || value === 'dark' ? value : 'system';
  } catch {
    return 'system';
  }
}

/**
 * Light or dark colours. "system" follows the device (and changes with it, e.g. at sunset).
 * The choice is kept in this browser (localStorage): it is about this screen, not the account.
 * The theme itself is just an attribute on <html>: data-theme="dark" switches every CSS
 * variable in styles.css at once.
 */
@Injectable({ providedIn: 'root' })
export class ThemeService {
  private readonly media = window.matchMedia?.('(prefers-color-scheme: dark)');
  private readonly deviceDark = signal(this.media?.matches ?? false);

  readonly choice = signal<ThemeChoice>(savedChoice());
  /** The theme actually shown. */
  readonly theme = computed<'light' | 'dark'>(() => {
    const choice = this.choice();
    return choice === 'system' ? (this.deviceDark() ? 'dark' : 'light') : choice;
  });

  constructor() {
    this.media?.addEventListener('change', (event) => {
      this.deviceDark.set(event.matches);
      this.apply();
    });
    this.apply();
  }

  set(choice: ThemeChoice): void {
    this.choice.set(choice);
    try {
      if (choice === 'system') {
        localStorage.removeItem(KEY);
      } else {
        localStorage.setItem(KEY, choice);
      }
    } catch {
      // storage blocked: the choice still works until the page is reloaded
    }
    this.apply();
  }

  /** The header button: switch to the other theme. */
  toggle(): void {
    this.set(this.theme() === 'dark' ? 'light' : 'dark');
  }

  private apply(): void {
    document.documentElement.dataset['theme'] = this.theme();
  }
}
