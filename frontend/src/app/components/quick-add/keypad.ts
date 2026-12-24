/** A key on the quick-add keypad: a digit, the decimal point, or "back" (delete one). */
export type KeypadKey = '0' | '1' | '2' | '3' | '4' | '5' | '6' | '7' | '8' | '9' | '.' | 'back';

const MAX_WHOLE_DIGITS = 7; // up to 9,999,999
const MAX_DECIMALS = 2; // money: 12.50, not 12.505

/**
 * The amount typed so far, after one more key.
 * The text is kept as typed ("12.", "0.5") so the screen shows exactly what was pressed;
 * keys that would make a wrong amount are ignored.
 */
export function pressKey(typed: string, key: KeypadKey): string {
  if (key === 'back') return typed.slice(0, -1);
  if (key === '.') {
    if (typed.includes('.')) return typed;
    return (typed || '0') + '.';
  }
  const [whole, decimals] = typed.split('.');
  if (decimals !== undefined) return decimals.length < MAX_DECIMALS ? typed + key : typed;
  if (whole === '0') return key; // "0" then "5" is "5", not "05"
  return whole.length < MAX_WHOLE_DIGITS ? typed + key : typed;
}

/** The number to save (0 when nothing useful is typed yet). */
export function typedAmount(typed: string): number {
  const value = Number(typed);
  return Number.isFinite(value) ? Math.round(value * 100) / 100 : 0;
}

/** A keyboard key ("7", "Backspace", ",") as a keypad key, or null for any other key. */
export function keyFromKeyboard(key: string): KeypadKey | null {
  if (/^[0-9]$/.test(key)) return key as KeypadKey;
  if (key === '.' || key === ',') return '.';
  if (key === 'Backspace') return 'back';
  return null;
}
