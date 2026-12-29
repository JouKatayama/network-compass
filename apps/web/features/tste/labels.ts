import type {
  ConstraintStatus,
  EffectDirection,
  EvidenceLevel,
  Feasibility,
  InterventionKind,
  InterventionStatus,
  ScenarioPurpose,
  SkillCoverageStatus,
  SupportPurpose,
  SupportType,
} from "../../lib/api/tste";

export const PURPOSE_LABEL: Record<ScenarioPurpose, string> = {
  balanced: "Balanced",
  delivery: "Delivery",
  growth: "Growth",
  opportunity: "Opportunity",
  realign: "Re:Align（配置変更なし）",
  resilience: "Resilience",
};

export const PURPOSE_HINT: Record<ScenarioPurpose, string> = {
  balanced: "稼働の偏りと拠点間の依存を抑える",
  delivery: "必須 Role の充足と検証済み Evidence を優先",
  growth: "公開された Stretch 希望をレビュー付きで組み込む",
  opportunity: "チーム外の Expert の支援や再利用できる資産を取り込む",
  realign: "人員は今のまま、役割・完了条件・レビュー・決定の記録を見直す",
  resilience: "Role ごとに副担当を置き、欠員時に引き継げるようにする",
};

export function purposesLabel(purposes: ScenarioPurpose[]): string {
  return purposes.map((p) => PURPOSE_LABEL[p]).join(" + ");
}

/** Only a fully confirmed team may be called executable; everything else says what is missing. */
export const FEASIBILITY_LABEL: Record<Feasibility, string> = {
  awaiting_approval: "承認待ち（実行不可）",
  feasible: "実行可能（全条件が確認済み）",
  feasible_with_confirmations: "確認待ちあり（実行前に確認が必要）",
  infeasible: "実行不可（必須条件の違反）",
};

export interface StatusPresentation {
  label: string;
  glyph: string;
  tone: "violation" | "pending" | "approval" | "ok";
}

export const STATUS_PRESENTATION: Record<ConstraintStatus, StatusPresentation> =
  {
    failed: { glyph: "✕", label: "必須違反", tone: "violation" },
    passed: { glyph: "✓", label: "充足", tone: "ok" },
    pending_confirmation: { glyph: "◌", label: "確認待ち", tone: "pending" },
    requires_approval: { glyph: "⚑", label: "承認待ち", tone: "approval" },
  };

export const SKILL_STATUS_PRESENTATION: Record<
  SkillCoverageStatus,
  StatusPresentation
> = {
  below_required: { glyph: "✕", label: "水準未満", tone: "violation" },
  met: { glyph: "✓", label: "充足", tone: "ok" },
  not_assigned: { glyph: "—", label: "未配置", tone: "pending" },
  supported_stretch: { glyph: "✓", label: "支援付き Stretch", tone: "ok" },
  unconfirmed: { glyph: "◌", label: "未確認", tone: "pending" },
};

export const EVIDENCE_LEVEL_LABEL: Record<EvidenceLevel, string> = {
  L1: "L1",
  L2: "L2",
  L3: "L3",
  L4: "L4",
  L5: "L5",
  unknown: "未確認",
};

/** UI-27: what a request is for. A fixed list, so a request never carries a private consultation. */
export const SUPPORT_PURPOSE_LABEL: Record<SupportPurpose, string> = {
  design_advice: "設計の相談",
  kickoff: "立ち上げの支援",
  knowledge_transfer: "知識の引き継ぎ",
  review: "レビュー",
};

export const SUPPORT_TYPE_LABEL: Record<SupportType, string> = {
  knowledge_transfer: "知識移転",
  mentor: "Mentor",
  review: "レビュー",
};

export const REASON_LABEL: Record<string, string> = {
  INFEASIBLE_HARD_CONSTRAINT: "必須条件を満たす組合せがない",
  INSUFFICIENT_EVIDENCE: "必須能力の証拠が不足・未確認",
  MENTOR_UNAVAILABLE: "必要な支援者が確保できない",
  NETWORK_ACCESS_DENIED: "Expert の支援が公開範囲外・撤回済み",
  ASSET_NOT_PERMITTED: "再利用が許可されていない資産がある",
  NO_BASELINE_TEAM: "人員を変えない案の基準となる現行チームがない",
  NO_CONSENTED_PREFERENCE: "本人が希望を公開していない",
  SOLVER_TIMEOUT: "探索が時間内に完了していない",
  SUPPORT_ACCEPTANCE_PENDING: "Expert の承諾待ち",
};

export function reasonLabel(code: string): string {
  return REASON_LABEL[code] ?? code;
}

/**
 * A note explaining *why* something is open. "No combination satisfies the hard constraint" is
 * only true for a violation; for an approval or a confirmation that is merely pending it would
 * read as a failure, so it is omitted there.
 */
export function reasonNote(
  status: ConstraintStatus,
  code: string | null,
): string {
  if (code === null) return "";
  if (code === "INFEASIBLE_HARD_CONSTRAINT" && status !== "failed") return "";
  return reasonLabel(code);
}

export function formatPercent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

export function formatPeriod(period: { start: string; end: string }): string {
  return `${period.start} 〜 ${period.end}`;
}

export const METRIC_LABEL: Record<string, string> = {
  critical_role_coverage: "必須 Role の充足",
  cross_location_dependencies: "拠点をまたぐ依存",
  disclosed_stretch_wishes: "公開された Stretch 希望",
  distinct_locations: "拠点数",
  min_core_overlap_hours: "最短のコアタイム重複(時間)",
  multi_role_people: "兼務している人数",
  peak_utilization: "ピーク稼働率",
  stretch_roles: "Stretch の Role",
  support_hours_confirmed: "確定した支援工数(h/週)",
  support_hours_pending: "承諾待ちの支援工数(h/週)",
  unconfirmed_items: "確認待ち・承認待ち",
  verified_skill_coverage: "検証済みスキル充足率",
};

const RATIO_METRICS = new Set([
  "critical_role_coverage",
  "peak_utilization",
  "verified_skill_coverage",
]);

export function formatMetricValue(
  metric: string,
  value: number | null,
): string {
  if (value === null) return "—";
  return RATIO_METRICS.has(metric) ? formatPercent(value) : String(value);
}

export const EVENT_LABEL: Record<string, string> = {
  asset_reuse_permission_missing: "資産の再利用許可が確認できなくなった",
  coordination_issue: "拠点間で認識相違が起きている（人は変えない）",
  demand_surge: "顧客の要求が増えた（Role の条件が増える）",
  location_change: "勤務地が変わった",
  member_unavailable: "メンバーが不在になった",
  mentor_pending: "支援者の承諾が保留に戻った",
  reviewer_unavailable: "レビュー担当がレビューできなくなった",
  skill_evidence_stale: "スキルの根拠が期限切れになった（再確認が必要）",
  stretch_wish: "本人が Stretch 希望を公開した",
  synchronous_window: "同期できる時間帯が変わった",
};

export const CHANGE_STATUS_LABEL: Record<string, string> = {
  appeared: "新しく生成された",
  changed: "変わった",
  disappeared: "生成できなくなった",
  unchanged: "変化なし",
};

export const DECISION_KIND_LABEL: Record<string, string> = {
  hold: "保留",
  recommend: "推薦",
  reject: "却下",
  request_change: "条件変更の依頼",
};

export const DECISION_STATUS_LABEL: Record<string, string> = {
  agreed_on_record: "記録上の合意（配置の確定ではありません）",
  awaiting_confirmations: "確認待ち",
  declined: "差し戻し（辞退あり）",
  recorded: "記録済み",
};

export const SLOT_STATE: Record<string, StatusPresentation> = {
  confirmed: { glyph: "✓", label: "確認済み", tone: "ok" },
  declined: { glyph: "✕", label: "辞退", tone: "violation" },
  pending: { glyph: "◌", label: "確認待ち", tone: "pending" },
};

/** Shown next to an answered slot: the buttons stay, and the last answer is the one kept. */
export const SLOT_REANSWER_NOTE =
  "回答済みです。答え直すこともでき、最後の答えが記録になります。";

export function slotLabel(
  slot: string,
  personName: (id: string) => string,
): string {
  if (slot === "pl") return "PL";
  if (slot === "staffing") return "Staffing";
  return `本人: ${personName(slot.replace(/^member:/, ""))}`;
}

export const ACTION_LABEL: Record<string, string> = {
  answer_support: "支援依頼への回答",
  confirm_decision: "決裁の確認",
  edit_role_card: "Role 条件の編集",
  export_data: "データの書き出し",
  manage_identity_links: "ログインと本人の結び付きの管理（データ所有者）",
  manage_own_inputs: "自分の希望・支援の管理",
  record_decision: "決裁の記録",
  request_support: "支援の依頼",
  run_scenarios: "シナリオの生成・再計算",
  view_audit: "監査ログの閲覧",
  view_datasets: "データセットの閲覧",
  view_decisions: "決裁履歴の閲覧",
  view_kpi: "Executive Overview の閲覧",
  view_project: "案件・Role の閲覧",
  view_run: "シナリオ結果の閲覧",
  view_support_requests: "支援依頼の閲覧",
  view_review_cycle: "レビュー調整の閲覧",
  manage_review_cycle: "レビュー調整の版の作成",
};

/** What a person did, in words. The audit detail is a structured code, never free text. */
export const ACTIVITY_DETAIL_LABEL: Record<string, string> = {
  "answer:accept": "支援の依頼を承諾",
  "answer:decline": "支援の依頼を辞退",
  create_offer: "支援を登録",
  revoke_offer: "支援を撤回",
  revoke_preference: "希望の公開を撤回",
  save_preference: "希望を保存",
  update_offer: "支援の内容を変更",
  view_activity: "自分の操作の履歴を表示",
  view_my_decisions: "自分が関わる推薦を表示",
  view_profile: "自分の情報を表示",
  view_requests: "自分宛ての依頼を表示",
};

export function activityLabel(event: {
  action: string;
  detail: string | null;
}): string {
  return (
    (event.detail ? ACTIVITY_DETAIL_LABEL[event.detail] : undefined) ??
    ACTION_LABEL[event.action] ??
    event.action
  );
}

export function formatDateTime(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

export const INTERVENTION_KIND_LABEL: Record<InterventionKind, string> = {
  assign_reviewer: "レビュー担当の指定",
  decision_log: "決定の記録",
  definition_of_done: "完了条件（DoD）",
  approved_agent: "Agent による下書き支援",
  asset_reuse: "既存資産の再利用",
  mentor_review: "支援者によるレビュー",
  review_cadence: "レビューの頻度",
  sync_window: "同期の時間",
};

export const INTERVENTION_STATUS: Record<
  InterventionStatus,
  StatusPresentation
> = {
  confirmed: { glyph: "✓", label: "確認済み", tone: "ok" },
  pending_acceptance: {
    glyph: "…",
    label: "承諾待ち（確定扱いにしない）",
    tone: "pending",
  },
  pending_approval: {
    glyph: "…",
    label: "利用の承認・確認待ち（確定扱いにしない）",
    tone: "pending",
  },
  proposed: {
    glyph: "○",
    label: "提案（チームの合意が必要）",
    tone: "approval",
  },
};

export const EFFECT_METRIC_LABEL: Record<string, string> = {
  coordination_wait: "調整の待ち時間",
  duplicate_work_hours: "重複作業の工数",
  reviewer_time_commitment: "レビュー担当の時間負担",
  review_wait_time: "レビュー待ちの時間",
  rework_hours: "手戻りの工数",
  skill_gap_risk: "スキル不足によるリスク",
};

export const EFFECT_DIRECTION_LABEL: Record<EffectDirection, string> = {
  improve: "改善する見込み",
  neutral: "変化なし",
  unknown: "不明",
  worsen: "増える見込み",
};
