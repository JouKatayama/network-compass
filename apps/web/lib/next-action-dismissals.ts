import {
  dismissedIds,
  dismissInsight,
  restoreDismissed,
} from "./insight-dismissals";

/**
 * Which next actions the person set aside on the work hub. Kept in this browser only, for the same
 * number of days as a set-aside insight; nothing is sent anywhere.
 */
export const NEXT_ACTION_DISMISSALS_KEY = "nc_next_action_dismissals";

type Store = Parameters<typeof dismissedIds>[1];

export function dismissedActionIds(
  now?: number,
  store?: Store,
): ReadonlySet<string> {
  return dismissedIds(now, store, NEXT_ACTION_DISMISSALS_KEY);
}

export function dismissAction(
  id: string,
  now?: number,
  store?: Store,
): boolean {
  return dismissInsight(id, now, store, NEXT_ACTION_DISMISSALS_KEY);
}

export function restoreAction(
  id: string,
  now?: number,
  store?: Store,
): boolean {
  return restoreDismissed(id, now, store, NEXT_ACTION_DISMISSALS_KEY);
}
