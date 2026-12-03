import { api } from './api.js';
import { badge, clear, el, field, fillSelect, list, numberInput, showError } from './dom.js';
import { formatMoney, formatMultiplier, parseNumber } from './format.js';

const STATUS_TEXT = {
  unverified_assumption: 'unverified assumption',
  not_applied: 'not applied',
  no_adjustment_applied: 'no adjustment',
  reference_data: 'reference data',
};

export function initSalary(panel, meta) {
  const job = el('select', { name: 'job_title' });
  const industry = el('select', { name: 'industry' });
  const location = el('select', { name: 'location' });
  const education = el('select', { name: 'education' });
  const years = numberInput({ value: '1', min: 0, max: 50, step: '0.5', name: 'years_experience' });
  fillSelect(job, meta.roles, 'key', 'label', 'junior_engineer');
  fillSelect(industry, meta.industries, 'key', 'label', 'it_services');
  fillSelect(location, meta.locations, 'key', 'label', 'delhi_ncr');
  fillSelect(education, meta.education, 'key', 'label', 'bachelor');

  const result = el('div', { 'aria-live': 'polite' });
  const submit = el('button', { class: 'btn', type: 'submit', text: 'Estimate salary' });
  const form = el('form', { novalidate: true },
    field('Job title', job).root, field('Industry', industry).root, field('Location', location).root,
    field('Education', education, 'Recorded but not used: no evidence supports a specific premium.').root,
    field('Years of experience', years).root,
    el('div', { class: 'btn-row' }, submit));

  async function run(event) {
    if (event) event.preventDefault();
    const exp = parseNumber(years.value);
    if (exp === null) {
      showError(result, { message: 'Enter your years of experience as a number.' });
      return;
    }
    submit.disabled = true;
    clear(result).append(el('div', { class: 'placeholder' }, el('span', { class: 'spinner' }), 'Calculating…'));
    try {
      const data = await api.estimateSalary({
        job_title: job.value, industry: industry.value, location: location.value,
        education: education.value, years_experience: exp,
      });
      render(result, data);
    } catch (error) {
      showError(result, error);
    } finally {
      submit.disabled = false;
    }
  }
  form.addEventListener('submit', run);

  panel.append(el('div', { class: 'grid-2' },
    el('div', { class: 'panel' }, el('div', { class: 'panel-title', text: 'Your profile' }), form),
    el('div', {}, result)));
  clear(result).append(el('div', { class: 'panel placeholder', text: 'Fill in your profile and press “Estimate salary”.' }));
}

function render(root, data) {
  const isModel = data.method === 'trained_model';
  const factorRows = data.factors.map((f) => el('tr', {},
    el('td', { text: f.name }),
    el('td', { text: f.input }),
    el('td', { class: 'num', text: f.name === 'Role benchmark' ? '—' : formatMultiplier(f.multiplier) }),
    el('td', { class: 'num', text: f.name === 'Role benchmark' ? formatMoney(f.effect, data.currency)
      : (f.effect === 0 ? '±0' : (f.effect > 0 ? '+' : '−') + formatMoney(Math.abs(f.effect), data.currency)) }),
    el('td', {}, el('div', { class: `status ${f.status}`, text: STATUS_TEXT[f.status] || f.status }),
      el('div', { class: 'small muted', text: f.note }))));

  clear(root).append(
    el('div', { class: 'panel' },
      el('div', { class: 'panel-title', text: `Estimated annual base salary (${data.currency})` }),
      el('div', { class: 'estimate', text: formatMoney(data.estimate, data.currency) }),
      el('div', { class: 'range', text: `Range ${formatMoney(data.range_low, data.currency)} – ${formatMoney(data.range_high, data.currency)}` }),
      el('div', { class: 'small muted', text: data.range_basis }),
      el('div', { class: 'btn-row' },
        badge(isModel ? 'Trained model' : 'Illustrative baseline — not a trained model', isModel ? 'good' : 'warn'),
        badge(isModel ? `Evaluated on ${data.evidence.rows_total_validated} rows` : 'Source tier: unverified', isModel ? 'good' : 'warn')),
      el('div', { class: 'notice', text: isModel
        ? 'Prediction from a model trained and evaluated on the dataset described in About & Methodology.'
        : 'This estimate comes from an unverified reference table with assumed multipliers. No sample size or statistical confidence exists, so none is shown. Compare with employer-published ranges before relying on it.' }),
      ...data.warnings.map((w) => el('div', { class: 'notice', role: 'status', text: w }))),
    data.factors.length ? el('div', { class: 'panel' },
      el('div', { class: 'panel-title', text: 'How this number was built' }),
      el('div', { class: 'table-wrap' }, el('table', {},
        el('thead', {}, el('tr', {}, ...['Factor', 'Input', 'Multiplier', 'Effect', 'Status'].map((h, i) => el('th', { class: i === 2 || i === 3 ? 'num' : '', text: h })))),
        el('tbody', {}, factorRows,
          el('tr', { class: 'total' }, el('td', { text: 'Estimate (rounded)' }), el('td'), el('td'), el('td', { class: 'num', text: formatMoney(data.estimate, data.currency) }), el('td')))))) : null,
    el('div', { class: 'panel' },
      el('div', { class: 'panel-title', text: 'Limitations' }), list(data.limitations)));
}
