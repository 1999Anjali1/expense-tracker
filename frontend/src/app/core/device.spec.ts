import { describeDevice } from './device';

describe('describeDevice', () => {
  it('names common browsers and systems', () => {
    const mac =
      'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36';
    const iphone =
      'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1';
    const edge = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36 Edg/131.0';
    expect(describeDevice(mac)).toBe('Chrome on macOS');
    expect(describeDevice(iphone)).toBe('Safari on iOS');
    expect(describeDevice(edge)).toBe('Edge on Windows');
    expect(describeDevice('')).toBe('Unknown device');
    expect(describeDevice('curl/8.0')).toBe('curl/8.0');
  });
});
