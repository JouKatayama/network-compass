export type DfiRole = "member" | "pl" | "peer_reviewer" | "sponsor" | "admin";
export type JudgmentStatus =
  | "draft"
  | "pending_review"
  | "needs_information"
  | "escalation_requested"
  | "agreed_on_record"
  | "declined_on_record"
  | "withdrawn"
  | "cancelled";
export type JudgmentLevel = "l1" | "l2" | "l3" | "l4";
export type RiskFlag =
  "contract" | "budget" | "personnel" | "personal_data" | "security";
export type ReasonCode =
  | "policy_undefined"
  | "policy_conflict"
  | "authority_not_found"
  | "due_date_passed"
  | "security_or_contract_gate"
  | "request_revised"
  | "actor_not_permitted"
  | "invalid_transition";

export interface Classification {
  state: "classified" | "needs_policy_review";
  policyVersion: string;
  proposedLevel: JudgmentLevel | null;
  policyRuleId: string | null;
  ownerRole: string | null;
  escalationOwnerRole: string | null;
  reviewRequired: boolean;
  reasonCodes: ReasonCode[];
  unresolvedConditions: string[];
}

export interface SourceView {
  sourceId: string;
  title: string;
}

export type Continuation =
  | "safe_preparation"
  | "waits_for_judgment"
  | "unknown_dependency"
  | "no_pending_judgment";

/** What a PL declared about a task (ADR-021 S-2b). Absent means unknown, and unknown stops. */
export interface TaskPlan {
  taskId: string;
  projectRef: string;
  dependsOn: string[];
  requiredLevel: "l1" | "l2" | "l3";
  dueOn: string;
}

export type Readiness = "ready" | "blocked" | "unknown";
export type ReadinessReason =
  | "plan_missing"
  | "kind_unknown"
  | "waits_for_judgment"
  | "dependency_unknown"
  | "dependency_waiting"
  | "dependency_cycle"
  | "past_due";

export interface TaskReadiness {
  state: Readiness;
  reasons: ReadinessReason[];
}

export interface TaskView {
  task: {
    taskId: string;
    projectRef: string;
    title: string;
    workKind: "preparation" | "dependent" | null;
  };
  continuation: Continuation;
  blocked: boolean;
  pendingRequestId: string | null;
  plan: TaskPlan | null;
  readiness: TaskReadiness;
}

export interface NewTaskPlan {
  dependsOn: string[];
  requiredLevel: "l1" | "l2" | "l3";
  dueOn: string;
}

export interface JudgmentRequest {
  requestId: string;
  projectRef: string;
  taskRef: string | null;
  requesterRef: string;
  question: string;
  decisionType: string;
  riskFlags: RiskFlag[];
  options: string[];
  sourceRefs: string[];
  /** Free text the requester wrote; null or absent when they left it out. */
  purpose?: string | null;
  impactIfUndecided?: string | null;
  dueAt: string;
  revision: number;
  status: JudgmentStatus;
  classification: Classification | null;
  reviewNote: string | null;
  dataClass: "synthetic";
  mode: "shadow";
}

export interface RequestView {
  request: JudgmentRequest;
  overdue: boolean;
  isMine: boolean;
  canReview: boolean;
  /** The recorded delegation this viewer reviews under, when their own role does not own it. */
  viaDelegation: string | null;
  /** Only what this viewer may read; a source they cannot read is absent, not hidden. */
  sources: SourceView[];
  disclaimer: string;
}

export interface JudgmentEvent {
  eventType: string;
  oldStatus: JudgmentStatus;
  newStatus: JudgmentStatus;
  actorRef: string;
  revision: number;
  policyVersion: string | null;
  reasonCode: ReasonCode | null;
  occurredAt: string;
  delegationId: string | null;
}

export interface DfiAuditEvent {
  eventId: string;
  occurredAt: string;
  actorRole: DfiRole;
  actorId: string;
  action: string;
  outcome: "allowed" | "denied";
  targetId: string | null;
  detail: string | null;
}

export interface NewJudgment {
  projectRef: string;
  taskRef?: string;
  question: string;
  decisionType: string;
  riskFlags: RiskFlag[];
  options: string[];
  sourceRefs: string[];
  purpose?: string;
  impactIfUndecided?: string;
  dueAt: string;
}

export type RevisionContent = Omit<NewJudgment, "projectRef" | "taskRef">;

// ---- demo identity (ADR-016 is not decided; this is a claim, not a login) -------------------

export const DFI_ROLES: readonly DfiRole[] = [
  "member",
  "pl",
  "peer_reviewer",
  "sponsor",
  "admin",
];

export const DFI_ROLE_LABEL: Record<DfiRole, string> = {
  admin: "管理者（監査のみ）",
  member: "メンバー",
  peer_reviewer: "同僚レビュー担当",
  pl: "PL",
  sponsor: "スポンサー",
};

const ROLE_KEY = "dfi-role";
const ACTOR_KEY = "dfi-actor";
const IDENTITY_EVENT = "dfi-identity-change";
const DEFAULT_ROLE: DfiRole = "member";

function isRole(value: string | null): value is DfiRole {
  return value !== null && (DFI_ROLES as readonly string[]).includes(value);
}

export function getDfiRole(): DfiRole {
  if (typeof window === "undefined") return DEFAULT_ROLE;
  try {
    const stored = window.sessionStorage.getItem(ROLE_KEY);
    return isRole(stored) ? stored : DEFAULT_ROLE;
  } catch {
    return DEFAULT_ROLE;
  }
}

/** The server needs an actor id to tell people apart; a per-role demo id keeps roles distinct. */
export function getDfiActor(): string {
  if (typeof window === "undefined") return "";
  try {
    const stored = window.sessionStorage.getItem(ACTOR_KEY)?.trim();
    return stored ? stored : `demo-${getDfiRole().replace("_", "-")}`;
  } catch {
    return `demo-${DEFAULT_ROLE}`;
  }
}

export function setDfiIdentity(role: DfiRole, actor: string): void {
  try {
    window.sessionStorage.setItem(ROLE_KEY, role);
    window.sessionStorage.setItem(ACTOR_KEY, actor.trim());
  } catch {
    // storage unavailable: the defaults stay in effect
  }
  window.dispatchEvent(new Event(IDENTITY_EVENT));
}

export function subscribeDfiIdentity(onChange: () => void): () => void {
  window.addEventListener(IDENTITY_EVENT, onChange);
  window.addEventListener("storage", onChange);
  return () => {
    window.removeEventListener(IDENTITY_EVENT, onChange);
    window.removeEventListener("storage", onChange);
  };
}

function identityHeaders(): Record<string, string> {
  return { "X-DFI-Actor": getDfiActor(), "X-DFI-Role": getDfiRole() };
}

// ---- requests ----------------------------------------------------------------------------

export class DfiApiError extends Error {
  readonly status: number;
  readonly code: string | null;

  constructor(what: string, status: number, code: string | null) {
    super(`Failed to ${what}`);
    this.status = status;
    this.code = code;
  }
}

const CONFLICT_TEXT: Record<string, string> = {
  DFI_ACTOR_NOT_PERMITTED: "この依頼は、あなたの立場では審査できません。",
  DFI_AUTHORITY_NOT_FOUND:
    "次の担当が登録されていないため、エスカレーションできません。依頼は審査待ちのままです。",
  DFI_INVALID_TRANSITION: "いまの状態では、この操作はできません。",
  DFI_REQUEST_REVISED:
    "依頼が更新されました。最新の内容を見直してから、もう一度操作してください。",
};

/** What a person should read when a request fails. Never echoes server detail. */
export function dfiErrorText(error: unknown, fallback: string): string {
  if (error instanceof DfiApiError) {
    const known = error.code ? CONFLICT_TEXT[error.code] : undefined;
    if (known) return known;
    if (error.code === "DFI_SOURCE_NOT_AVAILABLE")
      return "選んだ出典は使えません。選び直してください。";
    if (error.code === "DFI_AUTH_NOT_CONFIGURED") {
      return "この環境では本人確認がまだ設定されていないため、判断フローは使えません。";
    }
    if (error.status === 404) return "その依頼は見つかりませんでした。";
    if (error.status === 403)
      return "このロールには、この操作は許可されていません。";
    if (error.status === 422) return "入力内容を確認してください。";
    if (error.status === 401) return "ロールと操作者IDを指定してください。";
  }
  return fallback;
}

async function failure(res: Response, what: string): Promise<DfiApiError> {
  let code: string | null = null;
  try {
    const body = (await res.json()) as { error?: { code?: string } };
    code = body.error?.code ?? null;
  } catch {
    // body is not JSON
  }
  return new DfiApiError(what, res.status, code);
}

async function readJson<T>(res: Response, what: string): Promise<T> {
  if (!res.ok) throw await failure(res, what);
  return (await res.json()) as T;
}

function get(url: string, signal?: AbortSignal): Promise<Response> {
  return fetch(url, {
    headers: { Accept: "application/json", ...identityHeaders() },
    signal,
  });
}

function post(url: string, body?: unknown): Promise<Response> {
  return fetch(url, {
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      ...identityHeaders(),
    },
    method: "POST",
  });
}

const BASE = "/api/dfi/requests";

export interface DfiFeatures {
  dfi: boolean;
  analytics: boolean;
}

export async function fetchDfiFeatures(
  signal?: AbortSignal,
): Promise<DfiFeatures> {
  try {
    const res = await fetch("/api/dfi/features", { signal });
    if (!res.ok) return { analytics: false, dfi: false };
    const body = (await res.json()) as Partial<DfiFeatures>;
    return { analytics: body.analytics === true, dfi: body.dfi === true };
  } catch {
    return { analytics: false, dfi: false };
  }
}

export interface AnalyticsCell {
  decisionType: string;
  suppressed: boolean;
  submitted: number | null;
  open: number | null;
  recorded: number | null;
  withdrawn: number | null;
  overdue: number | null;
  escalated: number | null;
  returned: number | null;
  medianHoursToRecord: number | null;
  attention: Attention[] | null;
}

export type Attention = "overdue" | "returned" | "escalated";

export interface AnalyticsReport {
  minCell: number | null;
  thresholdDecided: boolean;
  notice: string | null;
  cells: AnalyticsCell[];
  periodStart: string | null;
  periodEnd: string | null;
}

export async function fetchAnalytics(
  signal?: AbortSignal,
): Promise<AnalyticsReport> {
  return readJson(await get("/api/dfi/analytics", signal), "load analytics");
}

export async function fetchSources(
  signal?: AbortSignal,
): Promise<SourceView[]> {
  const body = await readJson<{ sources: SourceView[] }>(
    await get("/api/dfi/sources", signal),
    "load sources",
  );
  return body.sources;
}

export async function fetchTasks(signal?: AbortSignal): Promise<TaskView[]> {
  const body = await readJson<{ tasks: TaskView[] }>(
    await get("/api/dfi/tasks", signal),
    "load tasks",
  );
  return body.tasks;
}

export async function saveTaskPlan(
  taskId: string,
  plan: NewTaskPlan,
): Promise<TaskView> {
  return readJson(
    await post(`/api/dfi/tasks/${encodeURIComponent(taskId)}/plan`, plan),
    "save task plan",
  );
}

export async function clearTaskPlan(taskId: string): Promise<TaskView> {
  return readJson(
    await post(`/api/dfi/tasks/${encodeURIComponent(taskId)}/plan/clear`),
    "clear task plan",
  );
}

export async function fetchRequests(
  signal?: AbortSignal,
): Promise<RequestView[]> {
  const body = await readJson<{ requests: RequestView[] }>(
    await get(BASE, signal),
    "load requests",
  );
  return body.requests;
}

export async function fetchRequest(
  id: string,
  signal?: AbortSignal,
): Promise<RequestView> {
  return readJson(
    await get(`${BASE}/${encodeURIComponent(id)}`, signal),
    "load request",
  );
}

export async function fetchHistory(
  id: string,
  signal?: AbortSignal,
): Promise<JudgmentEvent[]> {
  const body = await readJson<{ events: JudgmentEvent[] }>(
    await get(`${BASE}/${encodeURIComponent(id)}/history`, signal),
    "load history",
  );
  return body.events;
}

export async function fetchDfiAudit(
  signal?: AbortSignal,
): Promise<DfiAuditEvent[]> {
  const body = await readJson<{ events: DfiAuditEvent[] }>(
    await get("/api/dfi/audit?limit=100", signal),
    "load audit",
  );
  return body.events;
}

export async function createRequest(data: NewJudgment): Promise<RequestView> {
  return readJson(await post(BASE, data), "create request");
}

export type RequestAction =
  | { kind: "submit" }
  | { kind: "withdraw" }
  | { kind: "cancel" }
  | { kind: "resubmit"; content: RevisionContent }
  | { kind: "request-info"; reason: string }
  | { kind: "record-agreement"; expectedRevision: number }
  | { kind: "record-decline"; expectedRevision: number; reason: string }
  | { kind: "escalate"; reason: "due_date_passed" | "authority_not_found" };

function bodyFor(action: RequestAction): unknown {
  switch (action.kind) {
    case "resubmit":
      return action.content;
    case "request-info":
      return { reason: action.reason };
    case "record-agreement":
      return { expectedRevision: action.expectedRevision };
    case "record-decline":
      return {
        expectedRevision: action.expectedRevision,
        reason: action.reason,
      };
    case "escalate":
      return { reason: action.reason };
    default:
      return undefined;
  }
}

export async function actOnRequest(
  id: string,
  action: RequestAction,
): Promise<RequestView> {
  const url = `${BASE}/${encodeURIComponent(id)}/${action.kind}`;
  return readJson(await post(url, bodyFor(action)), action.kind);
}

// ---- the rules and the delegation ledger (read only) ------------------------------------------

export type RuleStanding = "in_force" | "not_yet" | "ended";
export type DelegationStanding = "active" | "not_started" | "ended" | "revoked";

export interface PolicyRuleView {
  ruleId: string;
  decisionType: string;
  level: JudgmentLevel;
  ownerRole: string | null;
  escalationOwnerRole: string | null;
  confirmConditions: string[];
  validFrom: string;
  validUntil: string | null;
  standing: RuleStanding;
  delegable: boolean;
}

/** Where a read-only copy of the rules and the ledger came from (ADR-021 S-3b). */
export interface CopySource {
  sourceLabel: string;
  sourceVersion: string;
  sourceUpdatedOn: string;
  copiedOn: string;
  dataClass: "synthetic";
}

export interface PolicyView {
  policyVersion: string;
  asOf: string;
  rules: PolicyRuleView[];
  formalRoute: {
    ruleId: string;
    level: JudgmentLevel;
    delegable: boolean;
    triggers: RiskFlag[];
  };
  needsReview: string[];
  source: CopySource;
  note: string;
  dataClass: "synthetic";
  mode: "shadow";
  disclaimer: string;
}

export interface DelegationView {
  delegationId: string;
  delegatorRole: string;
  delegateRef: string;
  projectRef: string;
  maxLevel: JudgmentLevel;
  validFrom: string;
  validUntil: string;
  basis: string;
  standing: DelegationStanding;
}

export interface DelegationList {
  delegations: DelegationView[];
  asOf: string;
  source: CopySource;
  note: string;
  dataClass: "synthetic";
  mode: "shadow";
  disclaimer: string;
}

export async function fetchPolicy(signal?: AbortSignal): Promise<PolicyView> {
  return readJson(await get("/api/dfi/policies", signal), "load policy");
}

export async function fetchDelegations(
  signal?: AbortSignal,
): Promise<DelegationList> {
  return readJson(
    await get("/api/dfi/delegations", signal),
    "load delegations",
  );
}
