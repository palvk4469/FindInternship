// Injected into the application page on request. Fills FindIntern's prepared answers; never
// submits. Uses the same field reader as the FindIntern server (extract_form.js), so the
// field keys match the prepared plan. On job sites FindIntern can't submit to (Internshala,
// career pages), __findinternFillLetter fills just the student's cover letter and saved answers.
(() => {
  const norm = (t) => (t || "").toLowerCase().replace(/[^a-z0-9 ]+/g, " ").replace(/\s+/g, " ").trim();

  function setNativeValue(el, value) {
    // React tracks input values itself; set through the prototype setter so it notices.
    const proto = el.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype
      : el.tagName === "SELECT" ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(proto, "value").set.call(el, value);
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
  }

  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  function mark(el, ok) {
    const target = el.closest("label, div, li, fieldset") || el;
    target.style.outline = ok ? "2px solid #16a34a" : "2px solid #f59e0b";
    target.style.outlineOffset = "2px";
  }

  async function fillOne(item, fields) {
    let el = document.querySelector(`[data-fi-key="${CSS.escape(item.key)}"]`);
    let field = fields.find((f) => f.key === item.key);
    if (!el) {
      field = fields.find((f) => norm(f.label) === norm(item.label));
      el = field && document.querySelector(`[data-fi-key="${CSS.escape(field.key)}"]`);
    }
    if (!el) return false;
    const kind = field ? field.kind : item.kind;
    const value = String(item.value);
    if (kind === "radio" || kind === "checkbox") {
      const parts = kind === "checkbox" ? value.split(";").map((v) => v.trim()) : [value];
      let any = false;
      for (const part of parts) {
        const box = document.querySelector(`[data-fi-key="${CSS.escape(el.getAttribute("data-fi-key"))}"][data-fi-option="${CSS.escape(part)}"]`);
        if (box && !box.checked) { box.click(); any = true; } else if (box) any = true;
      }
      mark(el, any);
      return any;
    }
    if (kind === "select") {
      const option = [...el.options].find((o) => o.text.trim() === value);
      if (!option) { mark(el, false); return false; }
      setNativeValue(el, option.value);
    } else if (kind === "combobox") {
      el.focus();
      el.click();
      setNativeValue(el, value);
      await sleep(400);
      const option = [...document.querySelectorAll('[role="option"]')].find((o) => o.innerText.trim() === value);
      if (option) option.click();
      else el.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    } else {
      setNativeValue(el, value);
    }
    mark(el, true);
    return true;
  }

  function attachResume(fields, base64) {
    const file = fields.find((f) => f.kind === "file" && /resume|cv|attach/i.test(f.label) && !/autofill|parse/i.test(f.label))
      || fields.find((f) => f.kind === "file" && f.required);
    if (!file || !base64) return false;
    const input = document.querySelector(`[data-fi-key="${CSS.escape(file.key)}"]`);
    const bytes = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
    const transfer = new DataTransfer();
    transfer.items.add(new File([bytes], "Resume.pdf", { type: "application/pdf" }));
    input.files = transfer.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
    mark(input, true);
    return true;
  }

  // keep: leave anything the student already typed (forms FindIntern didn't prepare).
  window.__findinternFill = async (kit, resumeBase64, keep = false) => {
    const scan = window.__findinternExtract();
    const result = { filled: 0, missing: [], resume: false };
    for (const item of kit.items) {
      if (keep) {
        const el = document.querySelector(`[data-fi-key="${CSS.escape(item.key)}"]`);
        const field = scan.fields.find((f) => f.key === item.key);
        if (el && !isEmpty(el, field)) continue;
      }
      if (await fillOne(item, scan.fields)) result.filled += 1;
      else result.missing.push(item.label);
    }
    const hasFile = scan.fields.some((f) => {
      const input = f.kind === "file" && document.querySelector(`[data-fi-key="${CSS.escape(f.key)}"]`);
      return input && input.files && input.files.length > 0;
    });
    result.resume = keep && hasFile ? false : attachResume(scan.fields, resumeBase64);
    for (const label of kit.open_questions) {
      const field = scan.fields.find((f) => norm(f.label) === norm(label));
      const el = field && document.querySelector(`[data-fi-key="${CSS.escape(field.key)}"]`);
      if (el) mark(el, false);
    }
    return result;
  };

  // "Why should you be hired for this role?" is Internshala's cover letter box.
  const LETTER = /why should (you|we|i) (be )?hire|cover letter|why (are you|you are|would you be|do you think you are) (a |the )?(good |right |great |best )?(fit|suitable|candidate)|why do you want (this|to (join|work))/i;

  const isEmpty = (el, field) => {
    if (field && (field.kind === "radio" || field.kind === "checkbox")) {
      return !document.querySelector(`[data-fi-key="${CSS.escape(field.key)}"]:checked`);
    }
    return el.isContentEditable ? !el.innerText.trim() : !String(el.value || "").trim();
  };

  // A saved answer typed as "Yes" picks "Yes, I am available to join immediately".
  function choose(options, answer) {
    const want = norm(answer);
    return options.find((o) => norm(o) === want)
      || options.find((o) => want && (norm(o).startsWith(`${want} `)))
      || null;
  }

  // Rich-text editors (Quill and the like) take typed text, not a value.
  function typeInto(el, text) {
    el.focus();
    document.getSelection().selectAllChildren(el);
    if (!document.execCommand("insertText", false, text)) el.innerText = text;
    el.dispatchEvent(new Event("input", { bubbles: true }));
  }

  function textNear(el) {
    let node = el.parentElement;
    for (let depth = 0; node && depth < 5; depth++, node = node.parentElement) {
      const text = (node.innerText || "").replace(el.innerText || "", "").trim();
      if (text) return text.split("\n").map((t) => t.trim()).filter(Boolean).slice(-3).join(" ");
    }
    return "";
  }

  function letterBox(fields) {
    const field = fields.find((f) => f.kind === "textarea" && LETTER.test(f.label));
    const el = field && document.querySelector(`[data-fi-key="${CSS.escape(field.key)}"]`);
    if (el && visibleBox(el)) return el;
    const editors = [...document.querySelectorAll('[contenteditable="true"]')].filter(visibleBox);
    const near = editors.find((e) => LETTER.test(textNear(e)));
    if (near) return near;
    // Otherwise the box the student clicked into before opening FindIntern.
    const active = document.activeElement;
    if (active && (active.tagName === "TEXTAREA" || active.isContentEditable)) return active;
    return null;
  }

  const visibleBox = (el) => !!(el.offsetWidth || el.offsetHeight) && getComputedStyle(el).visibility !== "hidden";

  window.__findinternFillLetter = async (kit, resumeBase64) => {
    const scan = window.__findinternExtract();
    const result = { filled: 0, letter: false, missing: [], resume: false };
    const box = kit.cover_letter ? letterBox(scan.fields) : null;
    if (box && isEmpty(box)) {
      if (box.isContentEditable) typeInto(box, kit.cover_letter);
      else setNativeValue(box, kit.cover_letter);
      mark(box, true);
      result.letter = true;
      result.filled += 1;
    } else if (box) {
      result.letter = true; // the student already wrote one: leave it
    }
    const saved = new Map(kit.answers.map((a) => [norm(a.question), a.answer]));
    for (const field of scan.fields) {
      if (field.kind === "file") continue;
      const el = document.querySelector(`[data-fi-key="${CSS.escape(field.key)}"]`);
      if (!el || el === box || !isEmpty(el, field)) continue; // never overwrite the student
      let value = saved.get(norm(field.label));
      if (value !== undefined && field.options && field.options.length) {
        value = field.kind === "checkbox" && field.options.length === 1
          ? (/^\s*(y|yes|agree|i agree|true)\b/i.test(value) ? field.options[0] : null)
          : choose(field.options, value);
      }
      if (value) {
        if (await fillOne({ key: field.key, kind: field.kind, label: field.label, value }, scan.fields)) {
          result.filled += 1;
          continue;
        }
      }
      if (field.kind === "textarea" || field.required) {
        mark(el, false);
        result.missing.push(field.label || "a question");
      }
    }
    result.resume = attachResume(scan.fields, resumeBase64);
    return result;
  };
})();
