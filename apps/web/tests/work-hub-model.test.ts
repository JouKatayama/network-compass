import { describe, expect, it } from "vitest";

import {
  blockLines,
  decisionActions,
  decisionCounts,
  orderActions,
  readingActions,
  type NextAction,
} from "../features/home/work-hub-model";
import { brief, request } from "./work-hub-fixtures";

const ids = (actions: NextAction[]) => actions.map((a) => a.id);

describe("decisionActions — what is waiting for this person", () => {
  it("lists a request to review, one that asked for information, and a draft", () => {
    const found = decisionActions(
      [
        request("review", { canReview: true, status: "pending_review" }),
        request("escalated", {
          canReview: true,
          status: "escalation_requested",
        }),
        request("info", { isMine: true, status: "needs_information" }),
        request("draft", { isMine: true, status: "draft" }),
      ],
      "project-a",
    );
    expect(found.map((a) => [a.id, a.reason])).toEqual([
      ["decision:review", "review_waiting"],
      ["decision:escalated", "review_waiting"],
      ["decision:info", "needs_information"],
      ["decision:draft", "draft"],
    ]);
  });

  it("does not list what is only waiting for someone else, or is finished", () => {
    const found = decisionActions(
      [
        request("mine-waiting", { isMine: true, status: "pending_review" }),
        request("mine-escalated", {
          isMine: true,
          status: "escalation_requested",
        }),
        request("agreed", { canReview: true, status: "agreed_on_record" }),
        request("declined", { isMine: true, status: "declined_on_record" }),
        request("withdrawn", { isMine: true, status: "withdrawn" }),
        request("cancelled", { isMine: true, status: "cancelled" }),
        request("not-mine", { status: "pending_review" }),
      ],
      "project-a",
    );
    expect(found).toEqual([]);
  });

  it("keeps to the chosen project, and takes all of them when none is chosen", () => {
    const requests = [
      request("a", { canReview: true, projectRef: "project-a" }),
      request("b", { canReview: true, projectRef: "project-b" }),
    ];
    expect(ids(decisionActions(requests, "project-a"))).toEqual(["decision:a"]);
    expect(ids(decisionActions(requests, null))).toEqual([
      "decision:a",
      "decision:b",
    ]);
  });

  it("takes the overdue flag from the source and never sets one itself", () => {
    const [late, fine] = decisionActions(
      [
        request("late", {
          canReview: true,
          dueAt: "2020-01-01T00:00:00Z",
          overdue: true,
        }),
        request("fine", {
          canReview: true,
          dueAt: "2020-01-01T00:00:00Z",
          overdue: false,
        }),
      ],
      null,
    );
    expect(late?.overdue).toBe(true);
    expect(fine?.overdue).toBe(false);
  });
});

describe("readingActions", () => {
  it("lists the required reading with the source of each item", () => {
    const found = readingActions(brief());
    expect(found.map((a) => a.label)).toEqual([
      "設計方針メモ",
      "レビュー運用メモ",
    ]);
    expect(found[0]?.source).toBe("サンプル資料1・版 2");
    expect(found.every((a) => a.kind === "reading" && a.due === null)).toBe(
      true,
    );
  });

  it("lists nothing when the block is unknown, instead of filling the gap", () => {
    expect(
      readingActions(
        brief("project-a", { must_read: { items: [], unknown: true } }),
      ),
    ).toEqual([]);
    expect(readingActions(null)).toEqual([]);
  });

  it("ignores what a block holds once it is marked unknown", () => {
    const stray = brief("project-a").blocks.find(
      (x) => x.kind === "must_read",
    )?.items;
    expect(stray?.length).toBeGreaterThan(0);
    const marked = brief("project-a", {
      goal_and_context: { items: stray ?? [], unknown: true },
      must_read: { items: stray ?? [], unknown: true },
    });
    expect(readingActions(marked)).toEqual([]);
    expect(blockLines(marked, "goal_and_context")).toBeNull();
  });

  it("gives each item an id of its own, per project", () => {
    expect(readingActions(brief("project-a"))[0]?.id).not.toBe(
      readingActions(brief("project-b"))[0]?.id,
    );
  });
});

describe("orderActions — due date first, then the source's own order", () => {
  const action = (id: string, due: string | null): NextAction => ({
    due,
    href: "/",
    id,
    kind: "decision",
    label: id,
    overdue: false,
    reason: "draft",
    source: null,
  });

  it("puts the earliest due first and the ones with no date last, in the order given", () => {
    const sorted = orderActions([
      action("no-date-1", null),
      action("late", "2026-12-20T00:00:00Z"),
      action("no-date-2", null),
      action("soon", "2026-12-05T00:00:00Z"),
    ]);
    expect(ids(sorted)).toEqual(["soon", "late", "no-date-1", "no-date-2"]);
  });

  it("breaks a tie on the date by id, so the same input is always in the same order", () => {
    const same = "2026-12-05T00:00:00Z";
    const input = [action("b", same), action("a", same), action("c", same)];
    expect(ids(orderActions(input))).toEqual(["a", "b", "c"]);
    expect(ids(orderActions([...input].reverse()))).toEqual(["a", "b", "c"]);
  });

  it("treats an unreadable date as no date", () => {
    expect(
      ids(
        orderActions([
          action("broken", "not a date"),
          action("ok", "2026-12-01T00:00:00Z"),
        ]),
      ),
    ).toEqual(["ok", "broken"]);
  });

  it("does not change the list it is given", () => {
    const input = [
      action("b", "2026-12-09T00:00:00Z"),
      action("a", "2026-12-01T00:00:00Z"),
    ];
    orderActions(input);
    expect(ids(input)).toEqual(["b", "a"]);
  });

  it("puts a decision with an earlier date before the reading, and a reading after the dated ones", () => {
    const sorted = orderActions([
      ...readingActions(brief()),
      ...decisionActions([request("d", { canReview: true })], "project-a"),
    ]);
    expect(sorted[0]?.kind).toBe("decision");
    expect(sorted.slice(1).every((a) => a.kind === "reading")).toBe(true);
  });
});

describe("decisionCounts", () => {
  it("counts what waits for review, what is the person's own and open, and what is overdue", () => {
    const counts = decisionCounts(
      [
        request("r1", { canReview: true, overdue: true }),
        request("r2", { canReview: true }),
        request("m1", { isMine: true, status: "needs_information" }),
        request("m2", { isMine: true, overdue: true, status: "draft" }),
        request("done", {
          canReview: true,
          isMine: true,
          overdue: true,
          status: "agreed_on_record",
        }),
        request("other", { overdue: true }),
      ],
      null,
    );
    expect(counts).toEqual({ mineOpen: 2, overdue: 2, toReview: 2 });
  });
});

describe("blockLines", () => {
  it("returns the lines with their sources, and null for an unknown block", () => {
    expect(blockLines(brief(), "goal_and_context")).toEqual([
      { source: "サンプル資料1・版 2", text: "サンプル案件の目的を示す文" },
    ]);
    expect(
      blockLines(
        brief("project-a", { goal_and_context: { items: [], unknown: true } }),
        "goal_and_context",
      ),
    ).toBeNull();
    expect(blockLines(null, "goal_and_context")).toBeNull();
  });
});
