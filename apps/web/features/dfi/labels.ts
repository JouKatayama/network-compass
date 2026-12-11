import type {
  Continuation,
  JudgmentLevel,
  JudgmentStatus,
  ReasonCode,
  RiskFlag,
} from "../../lib/api/dfi";
import type { StatusPresentation } from "../tste/labels";

export { formatDateTime } from "../tste/labels";

/** Every outcome is a record. No label here says "approved" (ADR-018, HC-T5). */
export const STATUS_PRESENTATION: Record<JudgmentStatus, StatusPresentation> = {
  agreed_on_record: { glyph: "✓", label: "合意を記録済み", tone: "ok" },
  cancelled: { glyph: "—", label: "取消し", tone: "pending" },
  declined_on_record: {
    glyph: "✕",
    label: "見送りを記録済み",
    tone: "violation",
  },
  draft: { glyph: "◌", label: "下書き", tone: "pending" },
  escalation_requested: {
    glyph: "⚑",
    label: "エスカレーション依頼中",
    tone: "approval",
  },
  needs_information: { glyph: "?", label: "情報の追加待ち", tone: "approval" },
  pending_review: { glyph: "◌", label: "審査待ち", tone: "pending" },
  withdrawn: { glyph: "—", label: "取下げ", tone: "pending" },
};

/** Blocked is the default. Only an explicitly marked preparation task is ever called safe. */
export const CONTINUATION_PRESENTATION: Record<
  Continuation,
  StatusPresentation
> = {
  no_pending_judgment: { glyph: "—", label: "判断待ちなし", tone: "pending" },
  safe_preparation: {
    glyph: "✓",
    label: "判断を待たずに進められる準備作業",
    tone: "ok",
  },
  unknown_dependency: {
    glyph: "✕",
    label: "依存が不明のため止める",
    tone: "violation",
  },
  waits_for_judgment: { glyph: "⚑", label: "判断を待つ", tone: "approval" },
};

export const WORK_KIND_LABEL = {
  dependent: "判断の結果に依存する作業",
  preparation: "準備作業（PL が指定）",
} as const;

export const OVERDUE_PRESENTATION: StatusPresentation = {
  glyph: "⏰",
  label: "期限超過",
  tone: "violation",
};

export const LEVEL_LABEL: Record<JudgmentLevel, string> = {
  l1: "L1 自己判断（ポリシーの範囲内）",
  l2: "L2 同僚のレビュー",
  l3: "L3 リードの判断",
  l4: "L4 正式な承認の導線へ（ここでは記録しません）",
};

export const RISK_LABEL: Record<RiskFlag, string> = {
  budget: "予算",
  contract: "契約",
  personal_data: "個人情報",
  personnel: "人事",
  security: "セキュリティ",
};

export const REASON_LABEL: Record<ReasonCode, string> = {
  actor_not_permitted: "この立場では操作できない",
  authority_not_found: "次の担当が登録されていない",
  due_date_passed: "期限を過ぎた",
  invalid_transition: "いまの状態では操作できない",
  policy_conflict: "ポリシーのルールが衝突している",
  policy_undefined: "該当するポリシーが無い",
  request_revised: "依頼が更新された",
  security_or_contract_gate:
    "契約・予算・人事・個人情報・セキュリティの条件がある",
};

export const OWNER_LABEL: Record<string, string> = {
  peer_reviewer: "同僚レビュー担当",
  pl: "PL",
  requester: "申請者本人",
  sponsor: "スポンサー",
};

/** The synthetic policy's judgment types. "other" is deliberately not in the policy. */
export const DECISION_TYPES: readonly { value: string; label: string }[] = [
  { label: "社内文書の構成", value: "internal_doc_structure" },
  { label: "設計の同僚レビュー", value: "peer_design_review" },
  { label: "検証対象の範囲の変更", value: "verification_scope_change" },
  { label: "優先順位の変更", value: "priority_change" },
  { label: "その他（ポリシーに未登録）", value: "other_unregistered" },
];

export function decisionTypeLabel(value: string): string {
  return DECISION_TYPES.find((d) => d.value === value)?.label ?? value;
}

export const EVENT_LABEL: Record<string, string> = {
  cancel: "取消し",
  escalate: "エスカレーション依頼",
  record_agreement: "合意を記録",
  record_decline: "見送りを記録",
  request_information: "情報を依頼",
  resubmit: "再提出",
  submit: "提出",
  withdraw: "取下げ",
};

export const AUDIT_ACTION_LABEL: Record<string, string> = {
  create_request: "依頼の作成",
  edit_own_request: "自分の依頼の操作",
  review_request: "審査の操作",
  view_audit: "監査ログの閲覧",
  view_delegations: "委任の台帳の閲覧",
  view_policy: "判断の規則の閲覧",
  view_request: "依頼の閲覧",
};
