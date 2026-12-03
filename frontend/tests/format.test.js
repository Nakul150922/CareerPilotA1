import test from 'node:test';
import assert from 'node:assert/strict';
import { formatMoney, formatPercent, formatMultiplier, parseNumber } from '../js/format.js';

test('INR uses lakh and crore', () => {
  assert.equal(formatMoney(550000, 'INR'), '₹5.50 L');
  assert.equal(formatMoney(25000000, 'INR'), '₹2.50 Cr');
  assert.equal(formatMoney(45000, 'INR'), '₹45,000');
  assert.equal(formatMoney(-550000, 'INR'), '-₹5.50 L');
});

test('other currencies use Intl formatting', () => {
  assert.equal(formatMoney(120000, 'USD'), '$120,000');
  assert.match(formatMoney(5000000, 'JPY'), /5,000,000/);
});

test('invalid amounts render a dash', () => {
  assert.equal(formatMoney(NaN, 'USD'), '—');
  assert.equal(formatMoney(undefined, 'INR'), '—');
});

test('percent and multiplier', () => {
  assert.equal(formatPercent(12.345), '12.3%');
  assert.equal(formatMultiplier(1.1054), '×1.11');
  assert.equal(formatMultiplier(null), '—');
});

test('parseNumber handles commas, blanks and junk', () => {
  assert.equal(parseNumber('1,200,000'), 1200000);
  assert.equal(parseNumber(''), null);
  assert.equal(parseNumber('abc'), null);
  assert.equal(parseNumber(' 3.5 '), 3.5);
  assert.equal(parseNumber(null), null);
});
