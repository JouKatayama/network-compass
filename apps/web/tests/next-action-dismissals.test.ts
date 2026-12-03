import { describe, expect, it } from "vitest";

import {
  DISMISSALS_KEY,
  DISMISS_DAYS,
  dismissedIds,
  dismissInsight,
  restoreDismissed,
} from "../lib/insight-dismissals";
import {
  NEXT_ACTION_DISMISSALS_KEY,
  dismissAction,
  dismissedActionIds,
  restoreAction,
} from "../lib/next-action-dismissals";

const DAY = 24 * 60 * 60 * 1000;
const NOW = 1_800_000_000_000;

class MemoryStore {
  data = new Map<string, string>();
  getItem(key: string) {
    return this.data.get(key) ?? null;
  }
  setItem(key: string, value: string) {
    this.data.set(key, value);
  }
}

describe("next-action marks are kept apart from insight marks", () => {
  it("uses its own key, so one list never shows up in the other", () => {
    const store = new MemoryStore();
    expect(dismissAction("decision:1", NOW, store)).toBe(true);
    expect(dismissInsight("skill_visibility", NOW, store)).toBe(true);
    expect([...dismissedActionIds(NOW, store)]).toEqual(["decision:1"]);
    expect([...dismissedIds(NOW, store)]).toEqual(["skill_visibility"]);
    expect([...store.data.keys()].sort()).toEqual(
      [DISMISSALS_KEY, NEXT_ACTION_DISMISSALS_KEY].sort(),
    );
  });

  it("forgets a mark after the same number of days as an insight", () => {
    const store = new MemoryStore();
    dismissAction("a", NOW, store);
    expect(
      dismissedActionIds(NOW + (DISMISS_DAYS - 1) * DAY, store).has("a"),
    ).toBe(true);
    expect(dismissedActionIds(NOW + DISMISS_DAYS * DAY, store).has("a")).toBe(
      false,
    );
  });
});

describe("restoring a set-aside item", () => {
  it("brings back only that item, at once", () => {
    const store = new MemoryStore();
    dismissAction("a", NOW, store);
    dismissAction("b", NOW, store);
    expect(restoreAction("a", NOW + 1, store)).toBe(true);
    expect([...dismissedActionIds(NOW + 1, store)]).toEqual(["b"]);
  });

  it("is harmless for an item that was never set aside", () => {
    const store = new MemoryStore();
    dismissAction("a", NOW, store);
    expect(restoreAction("never", NOW, store)).toBe(true);
    expect([...dismissedActionIds(NOW, store)]).toEqual(["a"]);
  });

  it("reports false when nothing can be saved, and never throws", () => {
    expect(restoreAction("a", NOW, null)).toBe(false);
    expect(restoreDismissed("", NOW, new MemoryStore())).toBe(false);
    const broken = {
      getItem: () => {
        throw new Error("blocked");
      },
      setItem: () => {
        throw new Error("blocked");
      },
    };
    expect(restoreAction("a", NOW, broken)).toBe(false);
    expect(dismissAction("a", NOW, broken)).toBe(false);
    expect(dismissedActionIds(NOW, broken).size).toBe(0);
  });

  it("does not remove the insight mark that has the same id", () => {
    const store = new MemoryStore();
    dismissInsight("same", NOW, store);
    dismissAction("same", NOW, store);
    restoreAction("same", NOW, store);
    expect(dismissedIds(NOW, store).has("same")).toBe(true);
    expect(dismissedActionIds(NOW, store).has("same")).toBe(false);
  });
});
