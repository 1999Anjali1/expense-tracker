import { TestBed } from '@angular/core/testing';

import { ThemeService } from './theme.service';

describe('ThemeService', () => {
  beforeEach(() => localStorage.clear());
  afterEach(() => localStorage.clear());

  it('starts with the system choice and puts the theme on <html>', () => {
    const themes = TestBed.inject(ThemeService);
    expect(themes.choice()).toBe('system');
    expect(['light', 'dark']).toContain(document.documentElement.dataset['theme']);
  });

  it('remembers a choice on this device and applies it', () => {
    const themes = TestBed.inject(ThemeService);
    themes.set('dark');
    expect(document.documentElement.dataset['theme']).toBe('dark');
    expect(localStorage.getItem('theme')).toBe('dark');
    themes.set('light');
    expect(document.documentElement.dataset['theme']).toBe('light');
    themes.set('system');
    expect(localStorage.getItem('theme')).toBeNull();
  });

  it('the header button switches to the other theme', () => {
    const themes = TestBed.inject(ThemeService);
    themes.set('light');
    themes.toggle();
    expect(themes.theme()).toBe('dark');
    themes.toggle();
    expect(themes.theme()).toBe('light');
  });

  it('a saved choice is read when the app starts', () => {
    localStorage.setItem('theme', 'dark');
    expect(TestBed.inject(ThemeService).choice()).toBe('dark');
  });
});
