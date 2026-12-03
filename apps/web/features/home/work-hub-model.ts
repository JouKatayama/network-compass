// What the work hub shows, worked out from what the Team Context and Decision Flow screens already
// read. Nothing here is stored or scored: an action is listed because a recorded fact says it is
// waiting for this person, and the order follows the due date, then the order the source gave.

import type { BriefView } from "../../lib/api/tci";
import type { RequestView } from "../../lib/api/dfi";

export type ActionKind = "decision" | "reading";

export type ActionReason =
  "review_waiting" | "needs_information" | "draft" | "must_read";

export interface NextAction {
  id: string;
  kind: ActionKind;
  reason: ActionReason;
  label: string;
  /** ISO time the source gives, or null when it gives none. */
  due: string | null;
  /** From the source's own derived flag; never stored. */
  overdue: boolean;
  href: string;
  /** The source of a reading, shown so the person can check it. */
  source: string | null;
}

const OPEN_FOR_REVIEW = new Set(["pending_review", "escalation_requested"]);
const OPEN = new Set([
  "draft",
  "pending_review",
  "needs_information",
  "escalation_requested",
]);

/** The requests waiting for this person to act: to review, to answer a question, or to submit. */
export function decisionActions(
  requests: readonly RequestView[],
  projectId: string | null,
): NextAction[] {
  const actions: NextAction[] = [];
  for (const view of requests) {
    const { request } = view;
    if (projectId !== null && request.projectRef !== projectId) continue;
    let reason: ActionReason | null = null;
    if (view.canReview && OPEN_FOR_REVIEW.has(request.status)) {
      reason = "review_waiting";
    } else if (view.isMine && request.status === "needs_information") {
      reason = "needs_information";
    } else if (view.isMine && request.status === "draft") {
      reason = "draft";
    }
    if (reason === null) continue;
    actions.push({
      due: request.dueAt,
      href: "/dfi",
      id: `decision:${request.requestId}`,
      kind: "decision",
      label: request.question,
      overdue: view.overdue,
      reason,
      source: null,
    });
  }
  return actions;
}

/** The required reading of the project, with the source each item comes from. */
export function readingActions(brief: BriefView | null): NextAction[] {
  if (!brief) return [];
  const block = brief.blocks.find((b) => b.kind === "must_read");
  if (!block || block.unknown) return [];
  return block.items.map((item) => ({
    due: null,
    href: "/tci",
    id: `reading:${brief.projectId}:${item.evidence.sourceRef}`,
    kind: "reading" as const,
    label: item.text,
    overdue: false,
    reason: "must_read" as const,
    source: `${item.evidence.title}・版 ${item.evidence.version}`,
  }));
}

/**
 * Items with a due date first, earliest first; then the rest in the order the source gave. The
 * same inputs always give the same list. Only tasks are ordered: no person is.
 */
export function orderActions(actions: readonly NextAction[]): NextAction[] {
  // A missing or unreadable date sorts after every real one.
  const time = (due: string | null) => {
    const value = due ? Date.parse(due) : Number.NaN;
    return Number.isFinite(value) ? value : Number.POSITIVE_INFINITY;
  };
  const indexed = actions.map((action, index) => ({ action, index }));
  indexed.sort((a, b) => {
    const da = time(a.action.due);
    const db = time(b.action.due);
    if (da !== db) return da < db ? -1 : 1;
    if (Number.isFinite(da) && a.action.id !== b.action.id) {
      return a.action.id < b.action.id ? -1 : 1;
    }
    return a.index - b.index;
  });
  return indexed.map((entry) => entry.action);
}

export interface DecisionCounts {
  /** Waiting for this person to review. */
  toReview: number;
  /** The person's own requests that are still open. */
  mineOpen: number;
  /** Open items for this person that are past their due date. */
  overdue: number;
}

export function decisionCounts(
  requests: readonly RequestView[],
  projectId: string | null,
): DecisionCounts {
  let toReview = 0;
  let mineOpen = 0;
  let overdue = 0;
  for (const view of requests) {
    const { request } = view;
    if (projectId !== null && request.projectRef !== projectId) continue;
    if (!OPEN.has(request.status)) continue;
    const waiting = view.canReview && OPEN_FOR_REVIEW.has(request.status);
    if (waiting) toReview += 1;
    if (view.isMine) mineOpen += 1;
    if (view.overdue && (waiting || view.isMine)) overdue += 1;
  }
  return { mineOpen, overdue, toReview };
}

/** The first block's items as plain text with their source, or null when the block is unknown. */
export function blockLines(
  brief: BriefView | null,
  kind: BriefView["blocks"][number]["kind"],
): { text: string; source: string }[] | null {
  const block = brief?.blocks.find((b) => b.kind === kind);
  if (!block || block.unknown) return null;
  return block.items.map((item) => ({
    source: `${item.evidence.title}・版 ${item.evidence.version}`,
    text: item.text,
  }));
}
