/**
 * Which insights the person chose not to see for now. Kept in this browser only: nothing is sent
 * to the server, so no record of it exists anywhere else. An entry expires, and the insight then
 * returns if it still applies.
 */

export const DISMISSALS_KEY = "nc_insight_dismissals";
export const DISMISS_DAYS = 30;
const DAY_MS = 24 * 60 * 60 * 1000;
const MAX_ENTRIES = 50;
const MAX_ID_LENGTH = 100;

type Store = Pick<Storage, "getItem" | "setItem">;

function browserStore(): Store | null {
  try {
    return typeof window === "undefined" ? null : window.localStorage;
  } catch {
    return null; // storage blocked
  }
}

function parse(raw: string | null): Record<string, number> {
  if (!raw) return {};
  try {
    const value: unknown = JSON.parse(raw);
    if (typeof value !== "object" || value === null || Array.isArray(value)) {
      return {};
    }
    const entries: Record<string, number> = {};
    for (const [id, at] of Object.entries(value)) {
      if (
        id.length <= MAX_ID_LENGTH &&
        typeof at === "number" &&
        Number.isFinite(at)
      ) {
        entries[id] = at;
      }
    }
    return entries;
  } catch {
    return {};
  }
}

function active(entries: Record<string, number>, now: number) {
  const result: Record<string, number> = {};
  for (const [id, at] of Object.entries(entries)) {
    const age = now - at;
    if (age >= 0 && age < DISMISS_DAYS * DAY_MS) result[id] = at;
  }
  return result;
}

/** The insight ids still set aside. An expired, odd or unreadable entry counts as not set aside. */
export function dismissedIds(
  now: number = Date.now(),
  store: Store | null = browserStore(),
  key: string = DISMISSALS_KEY,
): ReadonlySet<string> {
  if (!store) return new Set();
  try {
    return new Set(Object.keys(active(parse(store.getItem(key)), now)));
  } catch {
    return new Set();
  }
}

/** Sets one insight aside for DISMISS_DAYS. Returns false when it could not be remembered. */
export function dismissInsight(
  insightId: string,
  now: number = Date.now(),
  store: Store | null = browserStore(),
  key: string = DISMISSALS_KEY,
): boolean {
  if (!store || !insightId || insightId.length > MAX_ID_LENGTH) return false;
  try {
    const entries = active(parse(store.getItem(key)), now);
    entries[insightId] = now;
    const newest = Object.entries(entries)
      .sort((a, b) => b[1] - a[1])
      .slice(0, MAX_ENTRIES);
    store.setItem(key, JSON.stringify(Object.fromEntries(newest)));
    return true;
  } catch {
    return false;
  }
}

/** Brings one set-aside item back at once. Returns false when it could not be saved. */
export function restoreDismissed(
  id: string,
  now: number = Date.now(),
  store: Store | null = browserStore(),
  key: string = DISMISSALS_KEY,
): boolean {
  if (!store || !id) return false;
  try {
    const entries = active(parse(store.getItem(key)), now);
    delete entries[id];
    store.setItem(key, JSON.stringify(entries));
    return true;
  } catch {
    return false;
  }
}
