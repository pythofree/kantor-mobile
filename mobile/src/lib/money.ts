/**
 * Kwoty i kursy jako tekst (jak w API), arytmetyka na BigInt — nigdy na float.
 * Wycena w aplikacji jest tylko podglądem; ostateczną kwotę liczy serwer.
 */

const AMOUNT_RE = /^\d{1,12}(\.\d{1,2})?$/;

/** "1 000,5" → "1000.5" (użytkownik może wpisać przecinek i spacje). */
export function normalizeAmountInput(text: string): string {
  return text.replace(/\s/g, '').replace(',', '.');
}

export function isValidAmount(value: string): boolean {
  return AMOUNT_RE.test(value);
}

/** "4.3120", 4 → 43120n (liczba jednostek 10^-places). */
export function toUnits(value: string, places: number): bigint {
  const [whole, fraction = ''] = value.split('.');
  if (fraction.length > places) throw new Error(`Za dużo miejsc po przecinku: ${value}`);
  return BigInt(whole + fraction.padEnd(places, '0'));
}

/** 43120n, 4 → "4.3120" */
export function fromUnits(units: bigint, places: number): string {
  const negative = units < 0n;
  const digits = (negative ? -units : units).toString().padStart(places + 1, '0');
  const result = places === 0 ? digits : `${digits.slice(0, -places)}.${digits.slice(-places)}`;
  return negative ? `-${result}` : result;
}

/** Kwota (2 miejsca) × kurs (4 miejsca), zaokrąglenie ROUND_HALF_UP do 0,01 — tak samo jak na serwerze. */
export function multiplyMoney(amount: string, rate: string): string {
  const product = toUnits(amount, 2) * toUnits(rate, 4); // jednostki 10^-6
  const cents = (product + 5000n) / 10000n; // +0,5 grosza, potem obcięcie = HALF_UP dla liczb ≥ 0
  return fromUnits(cents, 2);
}

export function compareMoney(a: string, b: string): number {
  const diff = toUnits(a, 2) - toUnits(b, 2);
  return diff === 0n ? 0 : diff > 0n ? 1 : -1;
}

/** "9568.80" → "9 568,80" (zapis polski). */
export function formatMoney(value: string): string {
  const [whole, fraction] = value.split('.');
  const sign = whole.startsWith('-') ? '-' : '';
  const grouped = whole.replace('-', '').replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
  return `${sign}${grouped}${fraction !== undefined ? ',' + fraction : ''}`;
}

/** "4.3120" → "4,3120" */
export function formatRate(value: string): string {
  return value.replace('.', ',');
}
