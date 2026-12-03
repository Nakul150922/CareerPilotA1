/** Tiny DOM helpers. Text is always set via textContent, never innerHTML. */

export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (key === 'class') node.className = value;
    else if (key === 'text') node.textContent = value;
    else if (key === 'dataset') Object.assign(node.dataset, value);
    else if (key.startsWith('on') && typeof value === 'function') node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? '' : String(value));
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

export function clear(node) {
  node.replaceChildren();
  return node;
}

export function option(value, label) {
  return el('option', { value, text: label });
}

export function fillSelect(select, items, valueKey = 'key', labelKey = 'label', selected) {
  clear(select);
  for (const item of items) select.append(option(item[valueKey], item[labelKey]));
  if (selected !== undefined) select.value = selected;
}

let uid = 0;
/** A labelled form field; returns {root, input}. */
export function field(label, input, hint) {
  const id = input.id || `f${++uid}`;
  input.id = id;
  const root = el('div', { class: 'form-group' },
    el('label', { for: id, text: label }),
    input,
    hint ? el('div', { class: 'hint', text: hint }) : null);
  return { root, input };
}

export function numberInput({ value = '', min, max, step = 'any', placeholder, name } = {}) {
  return el('input', { type: 'number', inputmode: 'decimal', value, min, max, step, placeholder, name });
}

export function showError(container, error) {
  clear(container);
  container.append(el('div', { class: 'error-box', role: 'alert' },
    el('strong', { text: error.message || 'Something went wrong.' }),
    ...(error.issues || []).map((i) => el('div', { class: 'error-issue', text: `${i.field ? i.field + ': ' : ''}${i.message}` }))));
}

export function badge(text, kind = 'neutral') {
  return el('span', { class: `badge badge-${kind}`, text });
}

export function list(items, cls = 'plain-list') {
  return el('ul', { class: cls }, items.map((t) => el('li', { text: t })));
}
