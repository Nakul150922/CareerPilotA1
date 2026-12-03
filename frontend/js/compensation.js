import { api } from './api.js';
import { badge, clear, el, field, fillSelect, numberInput, showError, list } from './dom.js';
import { formatMoney, formatPercent, parseNumber } from './format.js';

const COMPONENTS = [
  ['base_salary', 'Base salary', 'c-base'],
  ['expected_bonus', 'Expected bonus', 'c-bonus'],
  ['vested_equity', 'Vested equity', 'c-equity'],
  ['sign_on_bonus', 'Sign-on bonus', 'c-signon'],
  ['benefits', 'Benefits', 'c-benefits'],
  ['retirement_contribution', 'Retirement contribution', 'c-retire'],
];

/** Builds the inputs for one offer. `read()` returns the API payload (without currency). */
function offerForm(name, defaults = {}) {
  const num = (opts) => numberInput({ min: 0, ...opts });
  const inputs = {
    base_salary: num({ value: defaults.base_salary ?? '', min: 1 }),
    bonus_target_pct: num({ value: defaults.bonus_target_pct ?? 0, max: 500 }),
    bonus_expected_payout_pct: num({ value: 100, max: 300 }),
    sign_on_bonus: num({ value: 0 }),
    equity_grant_value: num({ value: defaults.equity_grant_value ?? 0 }),
    vesting_years: num({ value: 4, min: 1, max: 10, step: 1 }),
    vesting_cliff_months: num({ value: 12, max: 120, step: 1 }),
    equity_value_change_pct_per_year: numberInput({ value: 0, min: -100, max: 1000 }),
    benefits_annual: num({ value: 0 }),
    retirement_employer_contribution_annual: num({ value: 0 }),
    annual_raise_pct: numberInput({ value: 0, min: -50, max: 100 }),
  };
  const frequency = el('select', {}, ...['monthly', 'quarterly', 'annually'].map((v) => el('option', { value: v, text: v })));
  const nameInput = el('input', { type: 'text', value: name, maxlength: 60 });
  const f = (label, key, hint) => field(label, inputs[key], hint).root;
  const root = el('fieldset', {},
    el('legend', { text: name }),
    field('Offer name', nameInput).root,
    f('Annual base salary', 'base_salary'),
    el('div', { class: 'row-2' }, f('Target bonus (% of base)', 'bonus_target_pct'), f('Expected payout (% of target)', 'bonus_expected_payout_pct')),
    f('Sign-on bonus (one-time, year 1)', 'sign_on_bonus'),
    f('Equity grant total value', 'equity_grant_value', 'Counted only as it vests.'),
    el('div', { class: 'row-2' }, f('Vesting years', 'vesting_years'), f('Cliff (months)', 'vesting_cliff_months')),
    el('div', { class: 'row-2' }, field('Vesting frequency', frequency).root, f('Share value change / yr (%)', 'equity_value_change_pct_per_year', 'Your assumption; 0 by default.')),
    f('Employer-paid benefits per year', 'benefits_annual'),
    f('Employer retirement contribution per year', 'retirement_employer_contribution_annual'),
    f('Assumed yearly raise (%)', 'annual_raise_pct', 'Applied from year 2; 0 by default.'));
  return {
    root,
    read() {
      const payload = { name: nameInput.value.trim() || name, vesting_frequency: frequency.value };
      for (const [key, input] of Object.entries(inputs)) {
        const value = parseNumber(input.value);
        payload[key] = value === null ? (key === 'base_salary' ? null : 0) : value;
      }
      return payload;
    },
  };
}

function breakdownBar(year1, currency) {
  const total = year1.total || 1;
  const bar = el('div', { class: 'bar-stack', role: 'img', 'aria-label': 'Year-1 compensation breakdown' });
  const legend = el('div', { class: 'legend' });
  for (const [key, label, cls] of COMPONENTS) {
    const value = year1[key];
    if (!value) continue;
    const seg = el('div', { class: `bar-seg ${cls}`, title: `${label}: ${formatMoney(value, currency)}` });
    seg.style.width = `${(value / total) * 100}%`;
    bar.append(seg);
    legend.append(el('span', {}, el('i', { class: cls }), label));
  }
  return el('div', {}, bar, legend);
}

function offerResult(offer, { showProjection = true } = {}) {
  const cur = offer.currency;
  const y1 = offer.year1;
  const rows = COMPONENTS.map(([key, label]) => el('tr', {}, el('td', { text: label }), el('td', { class: 'num', text: formatMoney(y1[key], cur) })));
  const projection = el('div', { class: 'table-wrap' }, el('table', {},
    el('thead', {}, el('tr', {}, el('th', { text: 'Year' }), ...['Base', 'Bonus', 'Equity', 'Other', 'Total'].map((h) => el('th', { class: 'num', text: h })))),
    el('tbody', {}, offer.projection.map((r) => el('tr', {},
      el('td', { text: String(r.year) }),
      el('td', { class: 'num', text: formatMoney(r.base_salary, cur) }),
      el('td', { class: 'num', text: formatMoney(r.expected_bonus, cur) }),
      el('td', { class: 'num', text: formatMoney(r.vested_equity, cur) }),
      el('td', { class: 'num', text: formatMoney(r.sign_on_bonus + r.benefits + r.retirement_contribution, cur) }),
      el('td', { class: 'num', text: formatMoney(r.total, cur) }))),
      el('tr', { class: 'total' }, el('td', { text: '5-yr' }), el('td'), el('td'), el('td'), el('td'), el('td', { class: 'num', text: formatMoney(offer.five_year_total, cur) })))));
  return el('div', { class: 'panel' },
    el('div', { class: 'panel-title', text: offer.name }),
    el('div', { class: 'table-wrap' }, el('table', {},
      el('tbody', {}, rows,
        el('tr', { class: 'total' }, el('td', { text: 'Year 1 total' }), el('td', { class: 'num', text: formatMoney(y1.total, cur) }))))),
    breakdownBar(y1, cur),
    el('dl', { class: 'kv' },
      el('dt', { text: 'Guaranteed' }), el('dd', { text: formatMoney(y1.guaranteed, cur) }),
      el('dt', { text: 'Variable' }), el('dd', { text: `${formatMoney(y1.variable, cur)} (${formatPercent(y1.variable_share_pct)} of total)` })),
    showProjection ? el('div', { class: 'panel-title', text: 'Five-year projection' }) : null,
    showProjection ? projection : null);
}

export function initCompensation(panel, meta) {
  const currency = el('select', {});
  fillSelect(currency, Object.entries(meta.currencies).map(([code, c]) => ({ key: code, label: `${code} — ${c.name}` })), 'key', 'label', 'INR');
  const results = el('div', { 'aria-live': 'polite' });
  const formsHost = el('div');
  let mode = 'compare';
  let forms = [];

  const modeButtons = ['compare', 'detail'].map((m) => el('button', {
    type: 'button', 'aria-pressed': String(m === mode), text: m === 'compare' ? 'Compare offers' : 'Detailed calculation',
    onclick: () => setMode(m),
  }));
  const submit = el('button', { class: 'btn', type: 'button', text: 'Calculate', onclick: run });
  const print = el('button', { class: 'btn btn-outline', type: 'button', text: 'Print / save as PDF', onclick: () => window.print() });

  function setMode(next) {
    mode = next;
    modeButtons.forEach((b, i) => b.setAttribute('aria-pressed', String((i === 0) === (mode === 'compare'))));
    clear(formsHost);
    forms = mode === 'compare'
      ? [offerForm('Offer A', { base_salary: 1200000 }), offerForm('Offer B', { base_salary: 1000000, equity_grant_value: 800000 })]
      : [offerForm('My offer')];
    forms.forEach((f) => formsHost.append(f.root));
    clear(results).append(el('div', { class: 'panel placeholder', text: 'Enter the details and press Calculate.' }));
  }

  async function run() {
    const payloads = forms.map((f) => ({ ...f.read(), currency: currency.value }));
    if (payloads.some((p) => p.base_salary === null)) {
      showError(results, { message: 'Enter a base salary for every offer.' });
      return;
    }
    submit.disabled = true;
    clear(results).append(el('div', { class: 'placeholder' }, el('span', { class: 'spinner' }), 'Calculating…'));
    try {
      if (mode === 'detail') {
        const data = await api.calculateOffer(payloads[0]);
        clear(results).append(offerResult(data), assumptions(data.assumptions), el('div', { class: 'btn-row no-print' }, print));
      } else {
        const data = await api.compareOffers({ offers: payloads });
        renderComparison(results, data, print);
      }
    } catch (error) {
      showError(results, error);
    } finally {
      submit.disabled = false;
    }
  }

  panel.append(
    el('div', { class: 'segmented', role: 'group', 'aria-label': 'Mode' }, ...modeButtons),
    el('div', { class: 'grid-2' },
      el('div', { class: 'panel' },
        el('div', { class: 'panel-title', text: 'Inputs (annual amounts)' }),
        field('Currency (applies to all offers)', currency, 'Offers must share a currency; no exchange-rate data is used.').root,
        formsHost, el('div', { class: 'btn-row' }, submit)),
      results));
  setMode('compare');
}

function assumptions(items) {
  return el('div', { class: 'panel' }, el('div', { class: 'panel-title', text: 'Assumptions' }), list(items));
}

function renderComparison(root, data, printButton) {
  const cur = data.currency;
  const rank = (title, rows) => el('div', {},
    el('div', { class: 'panel-title', text: title }),
    el('table', {}, el('tbody', {}, rows.map((r, i) => el('tr', {},
      el('td', { text: `${i + 1}. ${r.name}` }),
      el('td', { class: 'num', text: formatMoney(r.value, cur) }),
      el('td', { class: 'num', text: i === 0 ? 'best' : `${formatPercent(r.difference_from_best_pct)}` }))))));
  clear(root).append(
    el('div', { class: 'panel' },
      el('div', { class: 'panel-title', text: 'Summary' }),
      el('p', { text: data.summary }),
      el('div', { class: 'btn-row' }, badge('Variable pay is uncertain', 'warn')),
      rank('Year-1 total', data.rankings.year1_total),
      rank('Year-1 guaranteed pay only', data.rankings.year1_guaranteed),
      rank('Five-year total', data.rankings.five_year_total),
      list(data.notes)),
    el('div', { class: 'grid-cols' }, data.offers.map((o) => offerResult(o, { showProjection: false }))),
    el('div', { class: 'btn-row no-print' }, printButton));
}
