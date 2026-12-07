/** Pop-ups that ask something of the student (feedback, setup tips): at most one per visit. */
const VISIT_KEY = "fi_popup_this_visit";

/** True if no other pop-up has shown in this visit, and claims the visit for the caller. */
export function claimPopup(): boolean {
  try {
    if (window.sessionStorage.getItem(VISIT_KEY)) return false;
    window.sessionStorage.setItem(VISIT_KEY, "1");
  } catch {
    // Storage blocked: show it; the caller's own snooze still limits how often.
  }
  return true;
}

export function recallJSON<T extends object>(key: string): Partial<T> {
  try {
    return JSON.parse(window.localStorage.getItem(key) ?? "{}") as Partial<T>;
  } catch {
    return {};
  }
}

export function rememberJSON(key: string, value: object): void {
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Storage blocked: the pop-up may come back sooner, which is harmless.
  }
}
