// Uruchomienie: npm test (wbudowany test runner Node.js, bez dodatkowych bibliotek)
import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  compareMoney,
  formatMoney,
  formatRate,
  fromUnits,
  isValidAmount,
  multiplyMoney,
  normalizeAmountInput,
  toUnits,
} from './money.ts';

test('wycena jak na serwerze (ROUND_HALF_UP)', () => {
  assert.equal(multiplyMoney('100.00', '4.3120'), '431.20');
  assert.equal(multiplyMoney('50', '4.2266'), '211.33');
  assert.equal(multiplyMoney('0.05', '4.3130'), '0.22'); // 0,21565 → 0,22
  assert.equal(multiplyMoney('0.01', '0.0236'), '0.00');
});

test('brak błędów float', () => {
  // w float: 0.1 * 3 = 0.30000000000000004
  assert.equal(multiplyMoney('0.10', '3.0000'), '0.30');
  assert.equal(multiplyMoney('999999999999.99', '9.9999'), '9999899999999.90');
});

test('konwersja jednostek', () => {
  assert.equal(toUnits('4.312', 4), 43120n);
  assert.equal(toUnits('7', 2), 700n);
  assert.equal(fromUnits(5n, 2), '0.05');
  assert.equal(fromUnits(-12345n, 2), '-123.45');
  assert.throws(() => toUnits('1.234', 2));
});

test('walidacja i normalizacja wpisanej kwoty', () => {
  assert.equal(normalizeAmountInput('1 000,5'), '1000.5');
  assert.ok(isValidAmount('100'));
  assert.ok(isValidAmount('100.5'));
  assert.ok(!isValidAmount('100.555'));
  assert.ok(!isValidAmount('-1'));
  assert.ok(!isValidAmount(''));
  assert.ok(!isValidAmount('1e5'));
});

test('porównanie i formatowanie', () => {
  assert.equal(compareMoney('431.20', '431.2'), 0);
  assert.equal(compareMoney('100.00', '431.20'), -1);
  assert.equal(formatMoney('9568.80'), '9 568,80');
  assert.equal(formatMoney('100000.00'), '100 000,00');
  assert.equal(formatMoney('-431.20'), '-431,20');
  assert.equal(formatRate('4.3120'), '4,3120');
});
