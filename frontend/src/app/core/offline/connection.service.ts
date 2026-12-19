import { Injectable, signal } from '@angular/core';

/** Online or offline, updated live from the browser's online/offline events. */
@Injectable({ providedIn: 'root' })
export class ConnectionService {
  readonly online = signal(navigator.onLine);

  constructor() {
    window.addEventListener('online', () => this.online.set(true));
    window.addEventListener('offline', () => this.online.set(false));
  }
}
