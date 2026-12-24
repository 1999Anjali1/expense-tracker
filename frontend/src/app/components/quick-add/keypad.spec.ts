import { KeypadKey, keyFromKeyboard, pressKey, typedAmount } from './keypad';

const type = (keys: KeypadKey[]) => keys.reduce(pressKey, '');

describe('quick-add keypad', () => {
  it('types an amount with decimals', () => {
    expect(type(['2', '0', '.', '1', '2'])).toBe('20.12');
    expect(typedAmount('20.12')).toBe(20.12);
  });

  it('allows only two decimals and one point', () => {
    expect(type(['1', '.', '2', '5', '9'])).toBe('1.25');
    expect(type(['1', '.', '.', '5'])).toBe('1.5');
  });

  it('starts with 0 when the point comes first, and drops a leading 0', () => {
    expect(type(['.', '5'])).toBe('0.5');
    expect(type(['0', '7'])).toBe('7');
  });

  it('stops at 7 whole digits', () => {
    expect(type(['9', '9', '9', '9', '9', '9', '9', '9'])).toBe('9999999');
  });

  it('back deletes one key, and nothing typed is 0', () => {
    expect(type(['4', '5', 'back'])).toBe('4');
    expect(type(['4', 'back', 'back'])).toBe('');
    expect(typedAmount('')).toBe(0);
    expect(typedAmount('0.')).toBe(0);
  });

  it('understands the computer keyboard', () => {
    expect(keyFromKeyboard('7')).toBe('7');
    expect(keyFromKeyboard(',')).toBe('.');
    expect(keyFromKeyboard('Backspace')).toBe('back');
    expect(keyFromKeyboard('a')).toBeNull();
  });
});
