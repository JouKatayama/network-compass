// How many people to show per kind on the recommendations screen. A choice of this browser only:
// it is kept in localStorage and never sent anywhere except as the "limit" of the request itself.

export const LIMIT_KEY = "nc-reco-limit";
const CHANGE_EVENT = "nc-reco-limit-change";
export const DEFAULT_LIMIT = 3;
export const MIN_LIMIT = 1;
export const MAX_LIMIT = 6;

// Used only while storage refuses to be written, so the choice still holds for this visit.
let memory: number | null = null;

export function clampLimit(value: unknown): number {
  const n = typeof value === "number" ? value : Number(value);
  if (!Number.isInteger(n)) return DEFAULT_LIMIT;
  return Math.min(MAX_LIMIT, Math.max(MIN_LIMIT, n));
}

export function readLimit(): number {
  try {
    const raw = window.localStorage.getItem(LIMIT_KEY);
    return raw === null ? (memory ?? DEFAULT_LIMIT) : clampLimit(raw);
  } catch {
    return memory ?? DEFAULT_LIMIT;
  }
}

export function saveLimit(value: number): number {
  const limit = clampLimit(value);
  try {
    window.localStorage.setItem(LIMIT_KEY, String(limit));
    memory = null;
  } catch {
    memory = limit;
  }
  window.dispatchEvent(new Event(CHANGE_EVENT));
  return limit;
}

export function subscribeLimit(onChange: () => void): () => void {
  window.addEventListener(CHANGE_EVENT, onChange);
  window.addEventListener("storage", onChange);
  return () => {
    window.removeEventListener(CHANGE_EVENT, onChange);
    window.removeEventListener("storage", onChange);
  };
}
