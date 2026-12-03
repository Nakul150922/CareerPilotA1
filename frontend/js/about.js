import { clear, el, list } from './dom.js';

export function initAbout(panel, meta) {
  const sys = meta.system;
  const report = sys.trained_model_report;
  const implemented = [
    'Transparent baseline salary estimator with a factor-by-factor explanation.',
    'Compensation calculator: bonus, sign-on, vesting schedules (cliff, monthly/quarterly/annual), benefits, retirement, 5-year projection.',
    'Offer comparison that separates guaranteed from variable pay.',
    'Server-side negotiation coach with schema-validated output and a labelled rule-based fallback.',
    'Python data-validation pipeline and a reproducible RandomForest training pipeline (command line).',
  ];
  const notImplemented = [
    'No trained salary model ships with this project (no suitable dataset is bundled).',
    'No live or real-time market data, and no currency conversion.',
    'No tax modelling and no city-level adjustment for India.',
    'No speech evaluation: the old “practice” feature was removed because its scores were not real.',
  ];
  panel.append(
    el('div', { class: 'grid-cols' },
      el('div', { class: 'panel' }, el('div', { class: 'panel-title', text: 'Implemented' }), list(implemented)),
      el('div', { class: 'panel' }, el('div', { class: 'panel-title', text: 'Not implemented' }), list(notImplemented))),
    el('div', { class: 'panel' },
      el('div', { class: 'panel-title', text: 'Current salary method' }),
      el('dl', { class: 'kv' },
        el('dt', { text: 'Method' }), el('dd', { text: sys.salary_method === 'trained_model' ? 'Trained RandomForest' : 'Transparent baseline (not a trained model)' }),
        el('dt', { text: 'Coach' }), el('dd', { text: sys.coach_mode === 'llm' ? 'AI model (server-side)' : 'Rule-based prototype' })),
      report ? el('div', {},
        el('div', { class: 'panel-title', text: 'Held-out evaluation' }),
        el('dl', { class: 'kv' },
          el('dt', { text: 'Rows (validated)' }), el('dd', { text: String(report.rows_total_validated) }),
          el('dt', { text: 'MAE' }), el('dd', { text: report.test_metrics.mae.toFixed(0) }),
          el('dt', { text: 'RMSE' }), el('dd', { text: report.test_metrics.rmse.toFixed(0) }),
          el('dt', { text: 'R²' }), el('dd', { text: report.test_metrics.r2.toFixed(3) }),
          el('dt', { text: 'Median abs. error' }), el('dd', { text: report.test_metrics.median_absolute_error.toFixed(0) }))) : null),
    el('div', { class: 'panel' },
      el('div', { class: 'panel-title', text: 'Data-source reliability hierarchy' }),
      el('div', { class: 'table-wrap' }, el('table', {},
        el('thead', {}, el('tr', {}, ...['Source tier', 'Reliability', 'How it is used'].map((h) => el('th', { text: h })))),
        el('tbody', {}, sys.source_hierarchy.map((s) => el('tr', {}, el('td', { text: s.tier }), el('td', { text: s.reliability }), el('td', { text: s.usage }))))))),
    el('div', { class: 'panel' }, el('div', { class: 'panel-title', text: 'Known limitations' }), list(sys.limitations)));
}
