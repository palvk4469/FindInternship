// Copied from backend/app/appliers/extract_form.js (tests check they stay identical).
window.__findinternExtract = () => {
  const visible = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length) &&
    getComputedStyle(el).visibility !== 'hidden';
  const clean = t => (t || '').replace(/[*✱]/g, ' ').replace(/\(required\)/ig, ' ')
    .split('\n').map(s => s.trim()).filter(Boolean)[0] || '';
  const textOf = el => el ? clean(el.innerText || el.textContent) : '';
  const labelFor = el => {
    if (el.id) { const l = document.querySelector(`label[for="${CSS.escape(el.id)}"]`); if (l) return textOf(l); }
    const by = el.getAttribute('aria-labelledby');
    if (by) return by.split(/\s+/).map(i => textOf(document.getElementById(i))).filter(Boolean).join(' ');
    return '';
  };
  const questionNear = (el, exclude) => {
    let node = el.parentElement;
    for (let depth = 0; node && depth < 6; depth++, node = node.parentElement) {
      const legend = node.matches('fieldset') ? node.querySelector('legend') : null;
      if (legend) return textOf(legend);
      const cands = node.querySelectorAll(
        'legend, label, h3, h4, [class*="label"], [class*="question"], [class*="title"], p');
      const excludedIds = new Set(exclude.map(x => x.id).filter(Boolean));
      const optionTexts = new Set(exclude.map(x => labelFor(x)).filter(Boolean));
      for (const c of cands) {
        if (c.contains(el) || exclude.some(x => c.contains(x) || x.contains(c))) continue;
        if (c.tagName === 'LABEL' && excludedIds.has(c.htmlFor)) continue;
        if (optionTexts.has(textOf(c))) continue;
        if (c.querySelector('input,textarea,select')) continue;
        const t = textOf(c);
        if (t && t.length > 1) return t;
      }
    }
    return '';
  };
  const controls = [...document.querySelectorAll('input, textarea, select, [role="combobox"]')]
    .filter(el => el.type !== 'hidden' && el.type !== 'submit' && el.type !== 'button' &&
                  (visible(el) || el.type === 'file'));
  // Radios share a name. Checkbox groups don't always (Ashby names each box after its option),
  // but their ids share a prefix: "q_123[]_1", "q_123[]_2" / "...-labeled-checkbox-0".
  const groupName = el => el.type === 'radio' ? el.name
    : (el.id ? el.id.replace(/[-_]?\d+$/, '') : el.name);
  const fields = []; const groups = {};
  controls.forEach((el, i) => {
    const kind = el.tagName === 'SELECT' ? 'select' : el.tagName === 'TEXTAREA' ? 'textarea'
      : el.getAttribute('role') === 'combobox' || el.getAttribute('aria-autocomplete') ? 'combobox'
      : (el.type || 'text');
    // A control read before keeps its key, so reading the page again finds the same fields.
    const key = el.getAttribute('data-fi-key') || (
      (kind === 'radio' || kind === 'checkbox') && groupName(el) ? `g:${groupName(el)}` :
      el.name ? `n:${el.name}` : el.id ? `i:${el.id}` : `x:${i}`);
    if ((kind === 'radio' || kind === 'checkbox') && groupName(el)) {
      const optionLabel = labelFor(el) || textOf(el.closest('label')) || el.value;
      el.setAttribute('data-fi-key', key); el.setAttribute('data-fi-option', optionLabel);
      if (!groups[key]) {
        const members = controls.filter(m => m.type === el.type && groupName(m) === groupName(el));
        groups[key] = { key, kind, options: [], members,
          required: members.some(m => m.required || m.getAttribute('aria-required') === 'true') };
        fields.push(groups[key]);
      }
      groups[key].options.push(optionLabel);
      return;
    }
    el.setAttribute('data-fi-key', key);
    const own = labelFor(el) || el.getAttribute('aria-label') || '';
    const wrapped = textOf(el.closest('label'));
    let label = own || wrapped || questionNear(el, []);
    if (!label || /^(select|start typing|pick date)/i.test(label)) label = questionNear(el, []) || el.placeholder || '';
    const raw = (el.closest('label, div, li') || el).innerText || '';
    const required = el.required || el.getAttribute('aria-required') === 'true' || /[*✱]/.test(
      (el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`)?.innerText) || raw.slice(0, 200));
    const options = kind === 'select' ? [...el.options].map(o => o.text.trim()).filter(t => t && !/^select|^choose|^--/i.test(t)) : [];
    fields.push({ key, kind, label, required, options, accept: el.accept || '' });
  });
  for (const g of Object.values(groups)) {
    // A lone checkbox ("I agree to ...") is its own question.
    g.label = (g.options.length === 1 && g.options[0])
      ? g.options[0] : (questionNear(g.members[0], g.members) || g.options.join(' / '));
    delete g.members;
  }
  // A dropdown widget often sits next to a plain input carrying the same question
  // (React Select): keep the dropdown only.
  const comboLabels = new Set(fields.filter(f => f.kind === 'combobox').map(f => f.label));
  for (let i = fields.length - 1; i >= 0; i--) {
    if (fields[i].kind === 'text' && comboLabels.has(fields[i].label)) fields.splice(i, 1);
  }
  const html = document.documentElement.innerHTML;
  const captcha = /recaptcha|hcaptcha|challenges\.cloudflare\.com\/turnstile|cf-turnstile|data-sitekey/i.test(html);
  const login = !!document.querySelector('input[type="password"]');
  return { fields, captcha, login, title: document.title };
};
