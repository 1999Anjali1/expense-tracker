import { TestBed } from '@angular/core/testing';

import { InstallService, isAppleTouch } from './install.service';

const IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Safari/604.1';
const MAC = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Safari/605.1.15';

function browserOffers(outcome: 'accepted' | 'dismissed') {
  const prompt = vi.fn(async () => undefined);
  const event = Object.assign(new Event('beforeinstallprompt', { cancelable: true }), {
    prompt,
    userChoice: Promise.resolve({ outcome }),
  });
  window.dispatchEvent(event);
  return { event, prompt };
}

describe('InstallService', () => {
  it('knows iPhones and iPads, but not a normal Mac', () => {
    expect(isAppleTouch({ userAgent: IPHONE, maxTouchPoints: 5 })).toBe(true);
    expect(isAppleTouch({ userAgent: MAC, maxTouchPoints: 5 })).toBe(true); // an iPad
    expect(isAppleTouch({ userAgent: MAC, maxTouchPoints: 0 })).toBe(false);
  });

  it('shows the button only when the browser offers it, and once per offer', async () => {
    const service = TestBed.inject(InstallService);
    expect(service.state()).toBe('menu');
    await service.install(); // nothing offered: nothing happens

    const { event, prompt } = browserOffers('dismissed');
    expect(event.defaultPrevented).toBe(true); // no automatic banner
    expect(service.state()).toBe('ready');
    await service.install();
    expect(prompt).toHaveBeenCalledTimes(1);
    expect(service.state()).toBe('menu'); // the user said no

    browserOffers('accepted');
    await service.install();
    expect(service.state()).toBe('installed');
  });
});
