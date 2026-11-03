// Injected into the application page on request. Fills FindIntern's prepared answers; never
// submits. Uses the same field reader as the FindIntern server (extract_form.js), so the
// field keys match the prepared plan.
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

  window.__findinternFill = async (kit, resumeBase64) => {
    const scan = window.__findinternExtract();
    const result = { filled: 0, missing: [], resume: false };
    for (const item of kit.items) {
      if (await fillOne(item, scan.fields)) result.filled += 1;
      else result.missing.push(item.label);
    }
    result.resume = attachResume(scan.fields, resumeBase64);
    for (const label of kit.open_questions) {
      const field = scan.fields.find((f) => norm(f.label) === norm(label));
      const el = field && document.querySelector(`[data-fi-key="${CSS.escape(field.key)}"]`);
      if (el) mark(el, false);
    }
    return result;
  };
})();
