import { describe, expect, it } from "vitest";

import type { Action } from "../lib/api/generated";
import { ACTION_LABEL } from "../features/tste/labels";

// The audit screen falls back to the raw code for an action it has no words for. Every action the
// API can record should read as words, so a new one cannot ship without a label.
const ALL_ACTIONS: Record<Action, true> = {
  answer_support: true,
  confirm_decision: true,
  edit_role_card: true,
  export_data: true,
  manage_identity_links: true,
  manage_own_inputs: true,
  manage_review_cycle: true,
  record_decision: true,
  request_support: true,
  run_scenarios: true,
  view_audit: true,
  view_datasets: true,
  view_decisions: true,
  view_kpi: true,
  view_project: true,
  view_review_cycle: true,
  view_run: true,
  view_support_requests: true,
};

describe("audit action labels", () => {
  it("covers every action the API can record", () => {
    for (const action of Object.keys(ALL_ACTIONS)) {
      expect(ACTION_LABEL[action], action).toBeTruthy();
    }
  });

  it("has no label for an action the API does not know", () => {
    for (const label of Object.keys(ACTION_LABEL)) {
      expect(label in ALL_ACTIONS, label).toBe(true);
    }
  });
});
