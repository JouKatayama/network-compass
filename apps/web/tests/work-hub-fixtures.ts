import type { RequestView } from "../lib/api/dfi";
import type { BriefBlock, BriefView } from "../lib/api/tci";

const evidence = (ref: string, title: string) => ({
  sourceRef: ref,
  title,
  updatedAt: "2026-11-10T00:00:00Z",
  version: "2",
});

export function brief(
  projectId = "project-a",
  overrides: Partial<Record<BriefBlock["kind"], Partial<BriefBlock>>> = {},
): BriefView {
  const block = (
    kind: BriefBlock["kind"],
    title: string,
    items: string[],
  ): BriefBlock => ({
    items: items.map((text, i) => ({
      accessScope: "same_project_member",
      evidence: evidence(`${projectId}-${kind}-${i}`, `サンプル資料${i + 1}`),
      text,
    })),
    kind,
    note: null,
    title,
    unknown: false,
    ...overrides[kind],
  });
  const blocks = [
    block("goal_and_context", "目的・背景", ["サンプル案件の目的を示す文"]),
    block("my_assignments", "あなたの担当", ["設計担当: 設計案を作る"]),
    block("decisions", "決まっていること", ["レビューは毎週水曜"]),
    block("must_read", "必読資料", ["設計方針メモ", "レビュー運用メモ"]),
    block("review_method", "レビューの方法", ["週 1 回確認する"]),
  ];
  return {
    accessScope: "same_project_member",
    asOf: "2026-12-02T00:00:00Z",
    blocks,
    dataClass: "synthetic",
    disclaimer: "これは架空データです。",
    mode: "shadow",
    policyVersion: "tci-policy-1",
    projectId,
    projectName: projectId === "project-a" ? "サンプル案件A" : "サンプル案件B",
    unknownFields: blocks.filter((b) => b.unknown).map((b) => b.kind),
  };
}

export function request(
  id: string,
  over: {
    status?: RequestView["request"]["status"];
    dueAt?: string;
    projectRef?: string;
    isMine?: boolean;
    canReview?: boolean;
    overdue?: boolean;
    question?: string;
  } = {},
): RequestView {
  return {
    canReview: over.canReview ?? false,
    disclaimer: "これは架空データです。",
    isMine: over.isMine ?? false,
    overdue: over.overdue ?? false,
    request: {
      classification: null,
      dataClass: "synthetic",
      decisionType: "peer_design_review",
      dueAt: over.dueAt ?? "2026-12-10T00:00:00Z",
      mode: "shadow",
      options: [],
      projectRef: over.projectRef ?? "project-a",
      question: over.question ?? `サンプルの判断 ${id}`,
      requestId: id,
      requesterRef: "demo-member",
      reviewNote: null,
      revision: 1,
      riskFlags: [],
      sourceRefs: [],
      status: over.status ?? "pending_review",
      taskRef: null,
    },
    sources: [],
    viaDelegation: null,
  };
}
