/** Currency-aware formatting helpers (pure functions, unit-tested with node --test). */

const LAKH = 100_000;
const CRORE = 10_000_000;

export function formatMoney(amount, currency) {
  if (typeof amount !== 'number' || !Number.isFinite(amount)) return '—';
  if (currency === 'INR') {
    const sign = amount < 0 ? '-' : '';
    const abs = Math.abs(amount);
    if (abs >= CRORE) return `${sign}₹${(abs / CRORE).toFixed(2)} Cr`;
    if (abs >= LAKH) return `${sign}₹${(abs / LAKH).toFixed(2)} L`;
    return `${sign}₹${abs.toLocaleString('en-IN', { maximumFractionDigits: 0 })}`;
  }
  try {
    return new Intl.NumberFormat('en-US', {
      style: 'currency', currency, maximumFractionDigits: 0,
    }).format(amount);
  } catch {
    return `${currency} ${Math.round(amount).toLocaleString('en-US')}`;
  }
}

export function formatPercent(value, digits = 1) {
  if (typeof value !== 'number' || !Number.isFinite(value)) return '—';
  return `${value.toFixed(digits)}%`;
}

export function formatMultiplier(value) {
  return value === null || value === undefined ? '—' : `×${Number(value).toFixed(2)}`;
}

/** Parse a form field to a number; returns null for empty/invalid input. */
export function parseNumber(raw) {
  if (raw === null || raw === undefined) return null;
  const text = String(raw).replace(/,/g, '').trim();
  if (text === '') return null;
  const n = Number(text);
  return Number.isFinite(n) ? n : null;
}
