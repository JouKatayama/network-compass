import {
  EVIDENCE_LEVEL_LABEL,
  activityLabel,
  FEASIBILITY_LABEL,
  SKILL_STATUS_PRESENTATION,
  STATUS_PRESENTATION,
  purposesLabel,
  reasonLabel,
  reasonNote,
} from "../features/tste/labels";

describe("TSTE labels", () => {
  it("calls only a fully confirmed team executable", () => {
    const executable = Object.entries(FEASIBILITY_LABEL).filter(([, label]) =>
      label.startsWith("実行可能"),
    );
    expect(executable.map(([key]) => key)).toEqual(["feasible"]);
    expect(FEASIBILITY_LABEL.awaiting_approval).toContain("実行不可");
    expect(FEASIBILITY_LABEL.feasible_with_confirmations).not.toMatch(
      /^実行可能/,
    );
  });

  it("never relies on colour alone: every status has a glyph, a label and a tone", () => {
    for (const presentation of [
      ...Object.values(STATUS_PRESENTATION),
      ...Object.values(SKILL_STATUS_PRESENTATION),
    ]) {
      expect(presentation.glyph).not.toBe("");
      expect(presentation.label).not.toBe("");
      expect(presentation.tone).toBeTruthy();
    }
  });

  it("keeps empty, unconfirmed, and violating states distinct", () => {
    expect(STATUS_PRESENTATION.pending_confirmation.tone).not.toBe(
      STATUS_PRESENTATION.failed.tone,
    );
    expect(STATUS_PRESENTATION.requires_approval.tone).not.toBe(
      STATUS_PRESENTATION.failed.tone,
    );
    expect(STATUS_PRESENTATION.pending_confirmation.glyph).not.toBe(
      STATUS_PRESENTATION.requires_approval.glyph,
    );
  });

  it("treats unknown evidence as unconfirmed, not as a low level", () => {
    expect(EVIDENCE_LEVEL_LABEL.unknown).toBe("未確認");
  });

  it("labels reason codes and falls back to the code itself", () => {
    expect(reasonLabel("MENTOR_UNAVAILABLE")).toBe(
      "必要な支援者が確保できない",
    );
    expect(reasonLabel("SOMETHING_NEW")).toBe("SOMETHING_NEW");
  });

  it("joins merged purposes", () => {
    expect(purposesLabel(["delivery", "growth"])).toBe("Delivery + Growth");
  });

  it("does not call a pending approval or confirmation a failure", () => {
    expect(reasonNote("requires_approval", "INFEASIBLE_HARD_CONSTRAINT")).toBe(
      "",
    );
    expect(
      reasonNote("pending_confirmation", "INFEASIBLE_HARD_CONSTRAINT"),
    ).toBe("");
    expect(reasonNote("failed", "INFEASIBLE_HARD_CONSTRAINT")).toBe(
      "必須条件を満たす組合せがない",
    );
    expect(
      reasonNote("pending_confirmation", "SUPPORT_ACCEPTANCE_PENDING"),
    ).toBe("Expert の承諾待ち");
    expect(reasonNote("failed", null)).toBe("");
  });
});

describe("activityLabel", () => {
  it("describes what the person did from the structured detail", () => {
    expect(
      activityLabel({ action: "manage_own_inputs", detail: "save_preference" }),
    ).toBe("希望を保存");
    expect(
      activityLabel({
        action: "manage_own_inputs",
        detail: "revoke_preference",
      }),
    ).toBe("希望の公開を撤回");
    expect(
      activityLabel({ action: "answer_support", detail: "answer:accept" }),
    ).toBe("支援の依頼を承諾");
    expect(
      activityLabel({ action: "answer_support", detail: "answer:decline" }),
    ).toBe("支援の依頼を辞退");
  });

  it("falls back to the broad action, then to the raw code, and never shows an empty label", () => {
    expect(activityLabel({ action: "confirm_decision", detail: null })).toBe(
      "決裁の確認",
    );
    expect(
      activityLabel({ action: "confirm_decision", detail: "something_new" }),
    ).toBe("決裁の確認");
    expect(activityLabel({ action: "brand_new_action", detail: null })).toBe(
      "brand_new_action",
    );
  });
});
