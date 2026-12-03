import { api } from './api.js';
import { badge, clear, el, showError } from './dom.js';
import { initAbout } from './about.js';
import { initCoach } from './coach.js';
import { initCompensation } from './compensation.js';
import { initSalary } from './salary.js';

const TABS = ['predict', 'comp', 'coach', 'about'];

function setupTabs() {
  const select = (name, focus = false) => {
    for (const t of TABS) {
      const btn = document.getElementById(`tab-${t}`);
      const on = t === name;
      btn.setAttribute('aria-selected', String(on));
      btn.tabIndex = on ? 0 : -1;
      document.getElementById(`panel-${t}`).hidden = !on;
      if (on && focus) btn.focus();
    }
    history.replaceState(null, '', `#${name}`);
  };
  document.getElementById('tablist').addEventListener('click', (e) => {
    const btn = e.target.closest('[role="tab"]');
    if (btn) select(btn.id.replace('tab-', ''));
  });
  document.getElementById('tablist').addEventListener('keydown', (e) => {
    const current = TABS.findIndex((t) => document.getElementById(`tab-${t}`).getAttribute('aria-selected') === 'true');
    const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (step) { e.preventDefault(); select(TABS[(current + step + TABS.length) % TABS.length], true); }
    if (e.key === 'Home') { e.preventDefault(); select(TABS[0], true); }
    if (e.key === 'End') { e.preventDefault(); select(TABS[TABS.length - 1], true); }
  });
  const initial = location.hash.slice(1);
  select(TABS.includes(initial) ? initial : 'predict');
}

async function start() {
  setupTabs();
  let meta;
  try {
    meta = await api.metadata();
  } catch (error) {
    for (const t of TABS) showError(document.getElementById(`panel-${t}`), error);
    return;
  }
  const badges = document.getElementById('systemBadges');
  clear(badges).append(
    badge(meta.system.salary_method === 'trained_model' ? 'Trained model' : 'Baseline estimator · unverified data', meta.system.salary_method === 'trained_model' ? 'good' : 'warn'),
    badge(meta.system.coach_mode === 'llm' ? 'Coach: AI' : 'Coach: prototype', meta.system.coach_mode === 'llm' ? 'info' : 'warn'));
  initSalary(document.getElementById('panel-predict'), meta);
  initCompensation(document.getElementById('panel-comp'), meta);
  initCoach(document.getElementById('panel-coach'), meta);
  initAbout(document.getElementById('panel-about'), meta);
}

start();
