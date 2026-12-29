export type EvidenceLevel = "unknown" | "L1" | "L2" | "L3" | "L4" | "L5";
export type ScenarioPurpose =
  "delivery" | "balanced" | "growth" | "opportunity" | "resilience" | "realign";
export type ConstraintStatus =
  "passed" | "pending_confirmation" | "requires_approval" | "failed";
export type Feasibility =
  | "infeasible"
  | "awaiting_approval"
  | "feasible_with_confirmations"
  | "feasible";
export type SkillCoverageStatus =
  | "met"
  | "supported_stretch"
  | "unconfirmed"
  | "below_required"
  | "not_assigned";
export type SupportType = "review" | "mentor" | "knowledge_transfer";
export type AcceptanceStatus = "pending" | "accepted" | "declined";
export type Severity = "hard" | "soft";
export type HardRuleType =
  | "client_access"
  | "qualification"
  | "approval"
  | "confidentiality"
  | "contract";

export interface Period {
  start: string;
  end: string;
}

export interface DatasetSummary {
  datasetId: string;
  name: string;
  description: string;
  asOf: string;
  projectCount: number;
  roleCount: number;
  personCount: number;
  isFictitious: boolean;
}

export interface Project {
  projectId: string;
  name: string;
  outcome: string;
  period: Period;
  workLocations: string[];
}

export interface HardRule {
  ruleType: HardRuleType;
  description: string;
  severity: Severity;
  requiresApproval: boolean;
}

export interface SkillRequirement {
  skillId: string;
  minEvidenceLevel: EvidenceLevel;
  mustVerify: boolean;
  severity: Severity;
}

export interface RoleRequirement {
  roleId: string;
  projectId: string;
  title: string;
  objective: string;
  period: Period;
  requiredSkills: SkillRequirement[];
  capacityHoursPerWeek: number;
  hardRules: HardRule[];
  requiredReviewTouchpointsPerWeek: number;
  isCritical: boolean;
  allowsStretch: boolean;
}

export interface RoleCardForm {
  title: string;
  objective: string;
  capacityHoursPerWeek: number;
  requiredReviewTouchpointsPerWeek: number;
  isCritical: boolean;
  allowsStretch: boolean;
  requiredSkills: SkillRequirement[];
}

export interface Task {
  taskId: string;
  roleId: string;
  title: string;
  dependencyIds: string[];
  reviewerRoleId: string | null;
}

export interface ProjectOverview {
  dataset: DatasetSummary;
  projects: Project[];
  roles: RoleRequirement[];
  tasks: Task[];
}

export interface Assignment {
  roleId: string;
  personId: string;
  hoursPerWeek: number | null;
  isStretch: boolean;
}

export interface SupportRequest {
  requestId: string;
  offerId: string;
  roleId: string;
  hoursPerWeek: number;
  acceptanceStatus: AcceptanceStatus;
  /** Drafted by the engine for a plan and never sent (ADR-024). Read this, not the id. */
  isDraft?: boolean;
}

export interface ConstraintResult {
  constraintId: string;
  roleId: string | null;
  personId: string | null;
  status: ConstraintStatus;
  message: string;
  reasonCode: string | null;
  evidenceRefs: string[];
  remedies: string[];
}

export interface SkillCoverage {
  skillId: string;
  requiredLevel: EvidenceLevel;
  severity: Severity;
  status: SkillCoverageStatus;
  verifiedLevel: EvidenceLevel | null;
}

export interface RoleCoverage {
  roleId: string;
  assigneeId: string | null;
  skills: SkillCoverage[];
}

export interface Evaluation {
  feasibility: Feasibility;
  counts: {
    passed: number;
    pendingConfirmation: number;
    requiresApproval: number;
    failed: number;
  };
  results: ConstraintResult[];
  coverage: RoleCoverage[];
  unfilledCriticalRoleIds: string[];
  confirmedSupportHoursByRole: Record<string, number>;
}

export interface ObjectiveMetrics {
  criticalRoleCoverage: number;
  verifiedSkillCoverage: number;
  unconfirmedItems: number;
  peakUtilization: number;
  multiRolePeople: number;
  stretchRoles: number;
  disclosedStretchWishes: number;
  supportHoursConfirmed: number;
  supportHoursPending: number;
  crossLocationDependencies: number;
  distinctLocations: number;
  minCoreOverlapHours: number | null;
}

export interface Explanation {
  whySelected: string[];
  benefits: string[];
  tradeoffs: string[];
  uncertainties: string[];
  differencesFromOtherScenarios: string[];
  evidenceRefs: string[];
  dataAsOf: string;
}

export type InterventionKind =
  | "assign_reviewer"
  | "definition_of_done"
  | "decision_log"
  | "review_cadence"
  | "sync_window"
  | "mentor_review"
  | "approved_agent"
  | "asset_reuse";
export type InterventionStatus =
  "proposed" | "pending_acceptance" | "pending_approval" | "confirmed";
export type EffectDirection = "improve" | "neutral" | "worsen" | "unknown";

export interface Intervention {
  interventionId: string;
  kind: InterventionKind;
  summary: string;
  rationale: string;
  owner: "pl" | "team" | "reviewer" | "expert";
  status: InterventionStatus;
  roleId: string | null;
  effortHoursPerWeek: number | null;
}

export interface Backup {
  roleId: string;
  personId: string;
}

export interface OpportunityMetrics {
  externalSupportCount: number;
  assetReuseCount: number;
}

export interface ResilienceMetrics {
  singlePointsOfFailure: number;
  backupCoverage: number;
  maxRolesPerPerson: number;
}

export interface BlockedAsset {
  ref: string;
  reasonCode: string;
}

export interface AssetLabel {
  assetId: string;
  name: string;
  kind: "agent" | "knowledge" | "ip" | "template";
}

export interface ExpectedEffect {
  metric: string;
  direction: EffectDirection;
  confidence: string;
}

export interface Scenario {
  scenarioId: string;
  purposes: ScenarioPurpose[];
  proposal: { assignments: Assignment[]; backups?: Backup[] };
  supportPlan: SupportRequest[];
  evaluation: Evaluation;
  metrics: ObjectiveMetrics;
  explanation: Explanation;
  provisional: boolean;
  humanDecisionRequired: boolean;
  interventions?: Intervention[];
  expectedEffects?: ExpectedEffect[];
  blockedAssets?: BlockedAsset[];
  opportunity?: OpportunityMetrics | null;
  resilience?: ResilienceMetrics | null;
}

export interface UnavailablePurpose {
  purpose: ScenarioPurpose;
  reasonCode: string;
  detail: string;
  safeAlternatives: string[];
}

export interface GenerationFailure {
  reasonCode: string;
  detail: string;
  blockingRoleIds: string[];
  safeAlternatives: string[];
}

export interface RunMetadata {
  snapshotHash: string;
  rulesVersion: string;
  searchVersion: string;
  seed: number;
  asOf: string;
  nodeBudget: number;
  nodesExamined: number;
  candidateTeamsExamined: number;
  exhausted: boolean;
  timedOut: boolean;
  elapsedMs: number;
}

export interface WorkContextAction {
  topic: string;
  action: string;
  rationale: string;
}

export interface OperatingImprovement {
  baseAssignments: Assignment[];
  friction: ObjectiveMetrics;
  actions: WorkContextAction[];
  note: string;
}

export interface PersonLabel {
  personId: string;
  pseudonym: string;
  currentRole: string;
}

export interface RoleLabel {
  roleId: string;
  projectId: string;
  title: string;
  capacityHoursPerWeek: number;
  isCritical: boolean;
}

export interface OfferLabel {
  offerId: string;
  expertPersonId: string;
  skillIds: string[];
  supportType: SupportType;
}

export type ReplanEventType =
  | "member_unavailable"
  | "demand_surge"
  | "location_change"
  | "stretch_wish"
  | "coordination_issue"
  | "reviewer_unavailable"
  | "synchronous_window"
  | "skill_evidence_stale"
  | "mentor_pending"
  | "asset_reuse_permission_missing";

export interface ReplanEvent {
  eventType: ReplanEventType;
  personId?: string | null;
  roleId?: string | null;
  extraHoursPerWeek?: number;
  extraSkillId?: string | null;
  extraSkillMinLevel?: EvidenceLevel;
  extraReviewTouchpoints?: number;
  newLocation?: string | null;
  skillIds?: string[];
  offerId?: string | null;
  assetId?: string | null;
  coreHoursStart?: number | null;
  coreHoursEnd?: number | null;
}

export interface ObjectivePolicy {
  pendingWeight: number;
  stretchWeight: number;
  loadWeight: number;
  locationWeight: number;
  multiroleWeight: number;
  verifiedOnly: boolean;
  maxPeakUtilization: number | null;
}

export const DEFAULT_POLICY: ObjectivePolicy = {
  loadWeight: 1,
  locationWeight: 1,
  maxPeakUtilization: null,
  multiroleWeight: 1,
  pendingWeight: 1,
  stretchWeight: 1,
  verifiedOnly: false,
};

export interface Pin {
  roleId: string;
  personId: string;
}

export interface Exclusion {
  personId: string;
  roleId: string | null;
}

export interface SearchConfig {
  seed: number;
  keepTeamFixed?: boolean;
  policy: ObjectivePolicy;
  pins: Pin[];
  exclusions: Exclusion[];
  nodeBudget: number;
  solutionsPerVector: number;
  timeLimitSeconds: number;
}

export interface StoredRun {
  runId: string;
  datasetId: string;
  createdAt: string;
  project: Project;
  people: PersonLabel[];
  roles: RoleLabel[];
  offers: OfferLabel[];
  assets?: AssetLabel[];
  run: {
    metadata: RunMetadata;
    scenarios: Scenario[];
    unavailablePurposes: UnavailablePurpose[];
    failure: GenerationFailure | null;
    operatingImprovement: OperatingImprovement | null;
  };
  parentRunId: string | null;
  appliedEvents: ReplanEvent[];
  config: SearchConfig;
}

export interface TeamEditResult {
  proposal: { assignments: Assignment[] };
  supportPlan: SupportRequest[];
  evaluation: Evaluation;
  metrics: ObjectiveMetrics;
  canMarkExecutable: boolean;
  blocking: ConstraintResult[];
}

export interface ConstraintChange {
  constraintId: string;
  roleId: string | null;
  before: ConstraintStatus | null;
  after: ConstraintStatus | null;
  message: string;
}

export interface ExpertOption {
  roleId: string;
  skillId: string | null;
  offerId: string;
  expertPersonId: string;
  supportType: SupportType;
}

export interface ReplanImpact {
  events: ReplanEvent[];
  teamBefore: TeamEditResult | null;
  teamAfter: TeamEditResult | null;
  affectedRoleIds: string[];
  reasons: string[];
  constraintChanges: ConstraintChange[];
  expertOptions: ExpertOption[];
  additionalReviewRequirements: string[];
  uncoveredNeeds: string[];
  operatingImprovement: OperatingImprovement | null;
}

export type ChangeStatus = "unchanged" | "changed" | "appeared" | "disappeared";

export interface PurposeChange {
  purpose: ScenarioPurpose;
  status: ChangeStatus;
  beforeScenarioId: string | null;
  afterScenarioId: string | null;
  assignmentChanges: {
    roleId: string;
    beforePersonId: string | null;
    afterPersonId: string | null;
  }[];
  metricDeltas: {
    metric: string;
    before: number | null;
    after: number | null;
  }[];
}

export interface RunDiff {
  snapshotChanged: boolean;
  purposes: PurposeChange[];
}

export interface RecomputeResult {
  baseRunId: string;
  after: StoredRun;
  diff: RunDiff;
  impact: ReplanImpact | null;
}

export interface RunSettings {
  keepTeamFixed?: boolean;
  policy?: ObjectivePolicy;
  pins?: Pin[];
  exclusions?: Exclusion[];
}

export interface RecomputeRequest extends RunSettings {
  seed?: number;
  events?: ReplanEvent[];
}

export type ExportFormat = "json" | "roles_csv" | "evidence_csv";

// ---- demo role switch (MVP0) -------------------------------------------------------------

export type TsteRole = "pl" | "staffing" | "member" | "tno_hr" | "admin";

export const ROLE_LABEL: Record<TsteRole, string> = {
  admin: "管理者",
  member: "メンバー本人",
  pl: "PL",
  staffing: "Staffing",
  tno_hr: "T&O / HR",
};

const ROLE_KEY = "tste-role";
const ACTOR_KEY = "tste-actor";
const ROLE_EVENT = "tste-role-change";
const DEFAULT_ROLE: TsteRole = "pl";

function isRole(value: string | null): value is TsteRole {
  return value !== null && value in ROLE_LABEL;
}

export function getTsteRole(): TsteRole {
  if (typeof window === "undefined") return DEFAULT_ROLE;
  try {
    const stored = window.sessionStorage.getItem(ROLE_KEY);
    return isRole(stored) ? stored : DEFAULT_ROLE;
  } catch {
    return DEFAULT_ROLE;
  }
}

export function getTsteActor(): string {
  if (typeof window === "undefined") return "";
  try {
    return window.sessionStorage.getItem(ACTOR_KEY) ?? "";
  } catch {
    return "";
  }
}

export function setTsteIdentity(role: TsteRole, actor: string): void {
  try {
    window.sessionStorage.setItem(ROLE_KEY, role);
    window.sessionStorage.setItem(ACTOR_KEY, actor.trim());
  } catch {
    // storage unavailable: the default role stays in effect
  }
  window.dispatchEvent(new Event(ROLE_EVENT));
}

export function subscribeTsteIdentity(onChange: () => void): () => void {
  window.addEventListener(ROLE_EVENT, onChange);
  window.addEventListener("storage", onChange);
  return () => {
    window.removeEventListener(ROLE_EVENT, onChange);
    window.removeEventListener("storage", onChange);
  };
}

function identityHeaders(): Record<string, string> {
  const headers: Record<string, string> = { "X-TSTE-Role": getTsteRole() };
  const actor = getTsteActor();
  if (actor) headers["X-TSTE-Actor"] = actor;
  return headers;
}

export class TsteApiError extends Error {
  readonly status: number;
  readonly code: string | null;

  constructor(what: string, status: number, code: string | null) {
    super(`Failed to ${what}`);
    this.status = status;
    this.code = code;
  }
}

/** What a person should read when a request fails. Never echoes server detail. */
export function tsteErrorText(error: unknown, fallback: string): string {
  if (error instanceof TsteApiError) {
    if (error.status === 403)
      return "このロールには、この操作は許可されていません。";
    if (error.code === "TSTE_DECISION_BLOCKED") {
      return "必須条件を満たさない構成のため、推薦として記録できません。";
    }
    if (error.status === 422) return "入力内容を確認してください。";
    if (error.status === 409) {
      return "ほかの操作で内容が変わりました。読み込み直してから、もう一度お試しください。";
    }
    if (error.code === "TSTE_AUTH_NOT_CONFIGURED") {
      return "この環境では本人確認がまだ設定されていないため、チーム設計は使えません。";
    }
    if (error.status === 401) return "ロールが指定されていません。";
  }
  return fallback;
}

async function failure(res: Response, what: string): Promise<TsteApiError> {
  let code: string | null = null;
  try {
    const body = (await res.json()) as { error?: { code?: string } };
    code = body.error?.code ?? null;
  } catch {
    // body is not JSON
  }
  return new TsteApiError(what, res.status, code);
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

function post(
  url: string,
  body: unknown,
  signal?: AbortSignal,
): Promise<Response> {
  return fetch(url, {
    body: JSON.stringify(body),
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      ...identityHeaders(),
    },
    method: "POST",
    signal,
  });
}

export type IndicatorKind = "computed" | "recorded" | "not_measured";

export type IndicatorId =
  | "scenarios_offered"
  | "purposes_covered"
  | "verified_skill_coverage"
  | "unconfirmed_items"
  | "scenarios_with_unfilled_critical_role"
  | "decision_lead_time_seconds"
  | "decisions_recorded"
  | "support_acceptance_share"
  | "support_response_time_seconds"
  | "time_to_staff"
  | "rework"
  | "time_to_productivity"
  | "member_buy_in"
  | "usefulness_share"
  | "financial_benefit";

/** A single value, a minimum-maximum range, or nothing at all (not measured). */
export interface Indicator {
  indicatorId: IndicatorId;
  kind: IndicatorKind;
  value: number | null;
  minimum: number | null;
  maximum: number | null;
  sampleSize: number | null;
}

export interface KpiOverview {
  datasetId: string;
  generatedAt: string;
  dataClass: string;
  basedOnRunId: string | null;
  basedOnRunAt: string | null;
  runsRecorded: number;
  indicators: Indicator[];
}

export type GraphNodeType =
  | "project"
  | "role"
  | "task"
  | "skill"
  | "evidence"
  | "person"
  | "support_offer"
  | "asset"
  | "intervention";

export type GraphEdgeType =
  | "PROJECT_HAS_ROLE"
  | "ROLE_NEEDS_SKILL"
  | "TASK_REQUIRES_ROLE"
  | "PERSON_ASSIGNED_TO_ROLE"
  | "PERSON_HAS_VERIFIED_EVIDENCE"
  | "EVIDENCE_SUPPORTS_SKILL"
  | "OFFER_SUPPORTS_SKILL"
  | "ROLE_NEEDS_SUPPORT"
  | "ASSET_SUPPORTS_SKILL"
  | "INTERVENTION_MODIFIES_TASK_OR_REVIEW"
  | "BACKUP_FOR_ROLE";

export type EvidenceStatus = "verified" | "unknown" | "expired" | "unverified";

export interface EvidenceDetail {
  level: EvidenceLevel;
  status: EvidenceStatus;
  verifiedAt: string | null;
  validUntil: string | null;
  provenance: string | null;
  allowedPurposes: string[];
}

export interface GraphNode {
  id: string;
  type: GraphNodeType;
  label: string;
  status: string | null;
  evidence: EvidenceDetail | null;
}

export interface GraphEdge {
  source: string;
  target: string;
  type: GraphEdgeType;
  coverage: SkillCoverageStatus | null;
  requiredLevel: EvidenceLevel | null;
  severity: Severity | null;
  verifiedLevel: EvidenceLevel | null;
  supportStatus: AcceptanceStatus | null;
  hoursPerWeek: number | null;
}

export interface SkillCoverageView {
  skillId: string;
  requiredLevel: EvidenceLevel;
  severity: Severity;
  coverage: SkillCoverageStatus;
  verifiedLevel: EvidenceLevel | null;
  evidenceIds: string[];
}

export interface SupportView {
  requestId: string;
  offerId: string;
  expertLabel: string;
  supportType: SupportType;
  hoursPerWeek: number;
  status: AcceptanceStatus;
}

export type AssetAvailability =
  "usable" | "requires_approval" | "pending_confirmation";

export interface AssetView {
  assetId: string;
  name: string;
  kind: string;
  availability: AssetAvailability;
  skillId: string;
}

export interface BackupView {
  personId: string;
  label: string;
  agreement: string;
  evidenceIds: string[];
}

export interface InterventionView {
  interventionId: string;
  kind: InterventionKind;
  summary: string;
  rationale: string;
  owner: string;
  status: InterventionStatus;
  roleId: string | null;
  effortHoursPerWeek: number | null;
}

export interface EffectView {
  metric: string;
  direction: EffectDirection;
  confidence: string;
}

export interface RoleCoverageView {
  roleId: string;
  title: string;
  isCritical: boolean;
  assigneeId: string | null;
  assigneeLabel: string | null;
  constraintStatus: ConstraintStatus | null;
  skills: SkillCoverageView[];
  support: SupportView[];
  assets: AssetView[];
  backups: BackupView[];
}

export interface GraphProjection {
  projectionVersion: string;
  taxonomyVersion: string;
  rulesVersion: string;
  snapshotHash: string;
  dataClass: string;
  runId: string;
  scenarioId: string;
  feasibility: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  roles: RoleCoverageView[];
  warnings: string[];
  interventions: InterventionView[];
  expectedEffects: EffectView[];
  blockedAssetRefs: string[];
  opportunity: OpportunityMetrics | null;
  resilience: ResilienceMetrics | null;
}

export type ChangeKind = "added" | "removed" | "changed";

export interface SkillChange {
  skillId: string;
  coverageBefore: SkillCoverageStatus | null;
  coverageAfter: SkillCoverageStatus | null;
  verifiedLevelBefore: EvidenceLevel | null;
  verifiedLevelAfter: EvidenceLevel | null;
}

export interface SupportChange {
  offerId: string;
  expertLabel: string;
  change: ChangeKind;
  statusBefore: AcceptanceStatus | null;
  statusAfter: AcceptanceStatus | null;
}

export interface AssetChange {
  assetId: string;
  name: string;
  change: ChangeKind;
  availabilityBefore: AssetAvailability | null;
  availabilityAfter: AssetAvailability | null;
}

export interface BackupChange {
  personId: string;
  label: string;
  change: ChangeKind;
}

export interface RoleChange {
  roleId: string;
  title: string;
  assigneeBefore: string | null;
  assigneeAfter: string | null;
  constraintBefore: ConstraintStatus | null;
  constraintAfter: ConstraintStatus | null;
  skills: SkillChange[];
  support: SupportChange[];
  assets: AssetChange[];
  backups: BackupChange[];
}

export interface StatusCount {
  coverage: SkillCoverageStatus;
  before: number;
  after: number;
}

export interface ProjectionDiff {
  fromRunId: string;
  fromScenarioId: string;
  toRunId: string;
  toScenarioId: string;
  feasibilityBefore: string;
  feasibilityAfter: string;
  roles: RoleChange[];
  unchangedRoles: number;
  skillStatusCounts: StatusCount[];
  pendingSupportBefore: number;
  pendingSupportAfter: number;
  interventionsBefore: number;
  interventionsAfter: number;
}

export type ComplementKind = "support" | "asset" | "backup" | "review";

export interface Complement {
  kind: ComplementKind;
  ref: string;
  label: string;
  status: string;
  hoursPerWeek: number | null;
}

export interface ComplementElsewhere {
  scenarioId: string;
  complement: Complement;
}

export interface GapPlan {
  roleId: string;
  roleTitle: string;
  skillId: string;
  coverage: SkillCoverageStatus;
  requiredLevel: EvidenceLevel;
  severity: Severity;
  verifiedLevel: EvidenceLevel | null;
  here: Complement[];
  elsewhere: ComplementElsewhere[];
}

export interface ComplementPlan {
  planVersion: string;
  projectionVersion: string;
  taxonomyVersion: string;
  rulesVersion: string;
  snapshotHash: string;
  dataClass: string;
  runId: string;
  scenarioId: string;
  feasibility: string;
  gaps: GapPlan[];
  gapsWithoutAnyComplement: number;
  warnings: string[];
}

export interface TsteFeatures {
  capabilityGraph: boolean;
  /** ADR-024: review cycles. The API has its own switch of the same name. */
  reviewCycles?: boolean;
}

export async function fetchTsteDatasets(
  signal?: AbortSignal,
): Promise<DatasetSummary[]> {
  const body = await readJson<{ datasets: DatasetSummary[] }>(
    await get("/api/tste/datasets", signal),
    "fetch datasets",
  );
  return body.datasets;
}

export async function fetchTsteOverview(
  datasetId: string,
  signal?: AbortSignal,
): Promise<ProjectOverview> {
  return readJson<ProjectOverview>(
    await get(
      `/api/tste/datasets/${encodeURIComponent(datasetId)}/overview`,
      signal,
    ),
    "fetch overview",
  );
}

export async function fetchTsteKpi(
  datasetId: string,
  signal?: AbortSignal,
): Promise<KpiOverview> {
  return readJson<KpiOverview>(
    await get(
      `/api/tste/datasets/${encodeURIComponent(datasetId)}/kpi`,
      signal,
    ),
    "fetch kpi overview",
  );
}

export async function fetchTsteCapabilityGraph(
  runId: string,
  scenarioId: string,
  signal?: AbortSignal,
): Promise<GraphProjection> {
  return readJson<GraphProjection>(
    await get(
      `/api/tste/scenarios/${encodeURIComponent(runId)}/capability-graph?scenarioId=${encodeURIComponent(scenarioId)}`,
      signal,
    ),
    "fetch capability graph",
  );
}

export async function fetchTsteCapabilityPlan(
  runId: string,
  scenarioId: string,
  signal?: AbortSignal,
): Promise<ComplementPlan> {
  return readJson<ComplementPlan>(
    await get(
      `/api/tste/scenarios/${encodeURIComponent(runId)}/capability-graph/complements?scenarioId=${encodeURIComponent(scenarioId)}`,
      signal,
    ),
    "fetch capability plan",
  );
}

export async function fetchTsteCapabilityDiff(
  from: { runId: string; scenarioId: string },
  to: { runId: string; scenarioId: string },
  signal?: AbortSignal,
): Promise<ProjectionDiff> {
  const query = new URLSearchParams({
    fromRunId: from.runId,
    fromScenarioId: from.scenarioId,
    toRunId: to.runId,
    toScenarioId: to.scenarioId,
  });
  return readJson<ProjectionDiff>(
    await get(`/api/tste/capability-graph/diff?${query.toString()}`, signal),
    "fetch capability diff",
  );
}

/** Which optional features this deployment turned on. Failing to ask means off. */
export async function fetchTsteFeatures(
  signal?: AbortSignal,
): Promise<TsteFeatures> {
  try {
    const res = await get("/api/tste/features", signal);
    if (!res.ok) return { capabilityGraph: false, reviewCycles: false };
    const body = (await res.json()) as Partial<TsteFeatures>;
    return {
      capabilityGraph: body.capabilityGraph === true,
      reviewCycles: body.reviewCycles === true,
    };
  } catch {
    return { capabilityGraph: false, reviewCycles: false };
  }
}

// ---- review cycles (ADR-024) ------------------------------------------------------------------

export type CycleReadiness = "covered" | "unknown" | "short";
export type CycleSearch =
  "not_run" | "incomplete" | "found" | "infeasible_proven";
export type CycleStop = "choice_budget" | "handoff_granularity";
export type CycleReason =
  | "NO_SLOT_BEFORE_DUE"
  | "CAPACITY_CONFLICT"
  | "PENDING_SUPPORT"
  | "DEPENDENCY_OPEN";
export type CycleRegistration =
  "in_scope" | "late_add" | "deferred" | "cancelled";
export type CycleAdjustment =
  | "initial"
  | "late_add"
  | "deferred"
  | "cancelled"
  | "revised_due"
  | "correction";

/** When time a part may use is offered. Never who offers it. */
export interface CycleWindow {
  start: string;
  minutes: number;
  confirmed: boolean;
  source: "planned" | "support";
}

/** One piece of work in a deliverable, with its conditions and what confirmed time covers. */
export interface CyclePart {
  partId: string;
  role: string;
  minutes: number;
  latest: string | null;
  requires: string[];
  independent: boolean;
  singleAssignee: boolean;
  continuous: boolean;
  allocatedMin: number;
  gapMin: number;
  reasons: CycleReason[];
  windows: CycleWindow[];
}

/** One deliverable of a review cycle: minutes and reasons only, never a person. */
export interface CycleItem {
  itemId: string;
  registration: CycleRegistration;
  due: string;
  revisedDue: string | null;
  needMin: number;
  usableMin: number;
  gapMin: number;
  gapIfConfirmedMin: number;
  readiness: CycleReadiness;
  blockers: CycleReason[];
  /** Confirmed minutes by business day in one best plan (several plans may do as well). */
  byDay: { day: string; minutes: number }[];
  parts: CyclePart[];
}

export interface ReviewCycleView {
  cycleId: string;
  revision: number;
  latestRevision: number;
  asOf: string;
  decisionBy: string;
  zone: string;
  calendarVersion: string;
  environment: string;
  sourceClass: "observed" | "hypothetical";
  search: CycleSearch;
  stoppedBecause: CycleStop | null;
  choicesTried: number;
  choicesTotal: number;
  totals: {
    registered: number;
    covered: number;
    unknown: number;
    short: number;
    needMin: number;
    usableMin: number;
    gapMin: number;
  };
  items: CycleItem[];
  notInScope: string[];
  /** The days to show, read in the cycle's zone (YYYY-MM-DD). */
  days: { day: string; holiday: boolean }[];
  supportConfirmedMin: number;
  supportUnconfirmedMin: number;
  history: {
    version: number;
    adjustment: CycleAdjustment;
    createdAt: string;
  }[];
}

/** A cycle, or null when there is none by that id (the API does not say more than that). */
export async function fetchReviewCycle(
  datasetId: string,
  cycleId: string,
  revision?: number,
  signal?: AbortSignal,
): Promise<ReviewCycleView | null> {
  const query = revision ? `?revision=${revision}` : "";
  const res = await get(
    `/api/tste/datasets/${encodeURIComponent(datasetId)}/review-cycles/${encodeURIComponent(cycleId)}${query}`,
    signal,
  );
  if (res.status === 404) {
    const failed = await failure(res, "fetch review cycle");
    if (failed.code === "TSTE_REVIEW_CYCLE_NOT_FOUND") return null;
    throw failed;
  }
  return readJson<ReviewCycleView>(res, "fetch review cycle");
}

export function createReviewCycle(
  datasetId: string,
  body: Record<string, unknown>,
): Promise<ReviewCycleView> {
  return send(
    "POST",
    `/api/tste/datasets/${encodeURIComponent(datasetId)}/review-cycles`,
    body,
    "create review cycle",
  );
}

export async function runTsteScenarios(
  datasetId: string,
  seed: number,
  signal?: AbortSignal,
  settings: RunSettings = {},
): Promise<StoredRun> {
  return readJson<StoredRun>(
    await post(
      `/api/tste/datasets/${encodeURIComponent(datasetId)}/scenarios`,
      { seed, ...settings },
      signal,
    ),
    "generate scenarios",
  );
}

export async function fetchTsteRun(
  runId: string,
  signal?: AbortSignal,
): Promise<StoredRun> {
  return readJson<StoredRun>(
    await get(`/api/tste/scenarios/${encodeURIComponent(runId)}`, signal),
    "fetch run",
  );
}

// ---- UI-29: weekly demand against permitted hours (totals and per role; nothing per person) ---

export type WeekState = "within" | "peak" | "unknown";
export type CandidateKind =
  "shift_timing" | "split_review" | "accepted_support";

export interface WeekLoad {
  weekStart: string;
  weekEnd: string;
  demandHours: number;
  permittedHours: number;
  unmeasuredPeople: number;
  unassignedRoles: number;
  state: WeekState;
}

export interface RoleLoad {
  roleId: string;
  roleTitle: string;
  period: { start: string; end: string };
  demandHoursPerWeek: number;
  allocatedHoursPerWeek: number | null;
  supportConfirmedHours: number;
  supportPendingHours: number;
}

export interface AdjustmentCandidate {
  weekStart: string;
  roleIds: string[];
  kinds: CandidateKind[];
}

export interface CapacityPlan {
  scenarioId: string;
  weeks: WeekLoad[];
  roles: RoleLoad[];
  candidates: AdjustmentCandidate[];
  peakWeeks: number;
  unknownWeeks: number;
}

export async function fetchCapacityPlan(
  runId: string,
  scenarioId: string,
  signal?: AbortSignal,
): Promise<CapacityPlan> {
  const query = new URLSearchParams({ scenarioId });
  return readJson<CapacityPlan>(
    await get(
      `/api/tste/scenarios/${encodeURIComponent(runId)}/capacity?${query.toString()}`,
      signal,
    ),
    "fetch capacity plan",
  );
}

export async function recomputeTste(
  runId: string,
  request: RecomputeRequest,
  signal?: AbortSignal,
): Promise<RecomputeResult> {
  return readJson<RecomputeResult>(
    await post(
      `/api/tste/scenarios/${encodeURIComponent(runId)}/recompute`,
      request,
      signal,
    ),
    "recompute scenarios",
  );
}

export async function evaluateTsteTeam(
  runId: string,
  assignments: { roleId: string; personId: string; isStretch: boolean }[],
  signal?: AbortSignal,
): Promise<TeamEditResult> {
  return readJson<TeamEditResult>(
    await post(
      `/api/tste/scenarios/${encodeURIComponent(runId)}/evaluate-team`,
      { assignments },
      signal,
    ),
    "evaluate team",
  );
}

// ---- decisions and audit (TSTE-006) ---------------------------------------------------------

export type DecisionKind = "recommend" | "hold" | "reject" | "request_change";
export type DecisionStatus =
  "recorded" | "awaiting_confirmations" | "agreed_on_record" | "declined";
export type SlotState = "pending" | "confirmed" | "declined";
export type ConfirmationResponse = "confirm" | "decline";

export interface DecisionRecord {
  decisionId: string;
  runId: string;
  scenarioId: string | null;
  kind: DecisionKind;
  rationale: string | null;
  decidedByRole: TsteRole;
  decidedById: string | null;
  createdAt: string;
  snapshotHash: string;
  finalAssignments: Assignment[];
  feasibilityAtDecision: Feasibility | null;
  openConditions: string[];
  requiredSlots: string[];
  override: {
    before: Assignment[];
    after: Assignment[];
    changes: {
      roleId: string;
      beforePersonId: string | null;
      afterPersonId: string | null;
    }[];
    feasibility: Feasibility;
  } | null;
}

export interface DecisionView {
  decision: DecisionRecord;
  status: DecisionStatus;
  slots: {
    slot: string;
    state: SlotState;
    respondedByRole: TsteRole | null;
    respondedAt: string | null;
  }[];
  hasOpenConditions: boolean;
  noExternalWrite: boolean;
}

export interface DecisionInput {
  kind: DecisionKind;
  scenarioId?: string | null;
  rationale?: string | null;
  assignments?:
    { roleId: string; personId: string; isStretch: boolean }[] | null;
}

export interface AuditEvent {
  eventId: string;
  occurredAt: string;
  actorRole: TsteRole;
  actorId: string | null;
  action: string;
  outcome: "allowed" | "denied";
  runId: string | null;
  targetId: string | null;
  detail: string | null;
}

export async function fetchTsteDecisions(
  runId: string,
  signal?: AbortSignal,
): Promise<DecisionView[]> {
  const body = await readJson<{ decisions: DecisionView[] }>(
    await get(
      `/api/tste/scenarios/${encodeURIComponent(runId)}/decisions`,
      signal,
    ),
    "fetch decisions",
  );
  return body.decisions;
}

export async function recordTsteDecision(
  runId: string,
  input: DecisionInput,
  signal?: AbortSignal,
): Promise<DecisionView> {
  return readJson<DecisionView>(
    await post(
      `/api/tste/scenarios/${encodeURIComponent(runId)}/decisions`,
      input,
      signal,
    ),
    "record decision",
  );
}

export async function confirmTsteDecision(
  decisionId: string,
  slot: string,
  response: ConfirmationResponse,
  signal?: AbortSignal,
): Promise<DecisionView> {
  return readJson<DecisionView>(
    await post(
      `/api/tste/decisions/${encodeURIComponent(decisionId)}/confirmations`,
      { response, slot },
      signal,
    ),
    "confirm decision",
  );
}

export async function fetchTsteAudit(
  limit = 100,
  signal?: AbortSignal,
): Promise<AuditEvent[]> {
  const body = await readJson<{ events: AuditEvent[] }>(
    await get(`/api/tste/audit?limit=${limit}`, signal),
    "fetch audit log",
  );
  return body.events;
}

/** Downloads through fetch so the role header is sent (a plain link cannot send it). */
export async function downloadTsteExport(
  datasetId: string,
  format: ExportFormat,
): Promise<void> {
  const res = await get(
    `/api/tste/datasets/${encodeURIComponent(datasetId)}/export?format=${format}`,
  );
  if (!res.ok) throw await failure(res, "export dataset");
  const disposition = res.headers.get("content-disposition") ?? "";
  const filename =
    /filename="([^"]+)"/.exec(disposition)?.[1] ?? `${datasetId}.${format}`;
  const url = URL.createObjectURL(await res.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

// ---- the person's own screens (TSTE-007) ------------------------------------------------------

export type CollaborationNeed =
  | "sync_meeting_needed"
  | "written_spec_preferred"
  | "frequent_review_preferred"
  | "onsite_preferred";

export interface SharedPreference {
  preferenceId: string;
  personId: string;
  disclosureScope: string[];
  careerGoals: string[];
  stretchSkillIds: string[];
  collaborationNeeds: CollaborationNeed[];
  reviewTouchpointsPerWeek: number | null;
  expiresAt: string | null;
  revoked: boolean;
}

export interface SupportOffer {
  offerId: string;
  expertPersonId: string;
  skillIds: string[];
  supportType: SupportType;
  maxHoursPerWeek: number;
  disclosureScope: string[];
  expiresAt: string | null;
  revoked: boolean;
}

export interface MyOffer {
  offer: SupportOffer;
  inEffect: boolean;
  committedHours: number;
}

export interface MyProfile {
  datasetId: string;
  personId: string;
  pseudonym: string;
  asOf: string;
  preference: SharedPreference | null;
  preferenceInEffect: boolean;
  offers: MyOffer[];
  skillOptions: string[];
}

export interface PreferenceForm {
  useForComparison: boolean;
  careerGoals: string[];
  stretchSkillIds: string[];
  collaborationNeeds: CollaborationNeed[];
  reviewTouchpointsPerWeek: number | null;
  expiresAt: string | null;
}

export interface OfferForm {
  skillIds: string[];
  supportType: SupportType;
  maxHoursPerWeek: number;
  expiresAt: string | null;
  /** Off unless the person turns it on: time may then be asked for in a review cycle. */
  allowReviewSlots?: boolean;
}

/** What a support request is for (UI-27). A fixed list: there is no free text. */
export type SupportPurpose =
  "review" | "design_advice" | "kickoff" | "knowledge_transfer";

export interface IncomingRequest {
  requestId: string;
  offerId: string;
  roleId: string;
  roleTitle: string;
  projectName: string;
  hoursPerWeek: number;
  acceptanceStatus: AcceptanceStatus;
  requestedByRole: TsteRole;
  createdAt: string;
  answeredAt: string | null;
  purpose?: SupportPurpose | null;
  neededBy?: string | null;
  /** Set when the sender took the request back. It can no longer be answered. */
  withdrawnAt?: string | null;
  /** ADR-024: where it stands now, derived by the API when read. */
  state?: RequestState;
  revision?: number;
  revokedAt?: string | null;
  slot?: SupportSlot | null;
  slotConfirmedAt?: string | null;
  answerBy?: string | null;
  validUntil?: string | null;
}

/** Where a support request stands now (ADR-024). */
export type RequestState =
  "pending" | "accepted" | "declined" | "withdrawn" | "revoked" | "expired";

/** The exact time a request asks for in one part of a review cycle (ADR-024). */
export interface SupportSlot {
  cycleId: string;
  partId: string;
  start: string;
  minutes: number;
}

export interface RunSupportRequest {
  requestId: string;
  offerId: string;
  expertPseudonym: string;
  roleId: string;
  roleTitle: string;
  hoursPerWeek: number;
  acceptanceStatus: AcceptanceStatus;
  createdAt: string;
  answeredAt: string | null;
  purpose?: SupportPurpose | null;
  neededBy?: string | null;
  withdrawnAt?: string | null;
  state?: RequestState;
  revision?: number;
  revokedAt?: string | null;
  slot?: SupportSlot | null;
  slotConfirmedAt?: string | null;
  /** The caller sent it, by the server's rule for taking it back (FR-TSTE-10.11). */
  sentByYou?: boolean;
}

export interface MyDecision {
  decisionId: string;
  createdAt: string;
  kind: DecisionKind;
  status: DecisionStatus;
  mySlot: string;
  myState: SlotState;
  myRoles: { roleId: string; roleTitle: string; isStretch: boolean }[];
  hasOpenConditions: boolean;
  decidedByRole: TsteRole;
}

async function send<T>(
  method: "PUT" | "POST",
  url: string,
  body: unknown,
  what: string,
): Promise<T> {
  const res = await fetch(url, {
    body: JSON.stringify(body),
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      ...identityHeaders(),
    },
    method,
  });
  return readJson<T>(res, what);
}

export async function fetchMyProfile(
  datasetId: string,
  signal?: AbortSignal,
): Promise<MyProfile> {
  return readJson<MyProfile>(
    await get(
      `/api/tste/me/profile?datasetId=${encodeURIComponent(datasetId)}`,
      signal,
    ),
    "fetch profile",
  );
}

export function saveMyPreference(
  datasetId: string,
  form: PreferenceForm,
): Promise<MyProfile> {
  return send(
    "PUT",
    "/api/tste/me/preferences",
    { datasetId, ...form },
    "save preference",
  );
}

export function revokeMyPreference(datasetId: string): Promise<MyProfile> {
  return send(
    "POST",
    "/api/tste/me/preferences/revoke",
    { datasetId },
    "revoke preference",
  );
}

export function createMyOffer(
  datasetId: string,
  form: OfferForm,
): Promise<MyProfile> {
  return send(
    "POST",
    "/api/tste/me/support-offers",
    { datasetId, ...form },
    "create offer",
  );
}

/** Change what an offer of the person's own says. Hours already promised stay a floor. */
export function updateMyOffer(
  datasetId: string,
  offerId: string,
  form: OfferForm,
): Promise<MyProfile> {
  return send(
    "PUT",
    `/api/tste/me/support-offers/${encodeURIComponent(offerId)}`,
    { datasetId, ...form },
    "update offer",
  );
}

export function revokeMyOffer(
  datasetId: string,
  offerId: string,
): Promise<MyProfile> {
  return send(
    "POST",
    `/api/tste/me/support-offers/${encodeURIComponent(offerId)}/revoke`,
    { datasetId },
    "revoke offer",
  );
}

export async function fetchMyRequests(
  datasetId: string,
  signal?: AbortSignal,
): Promise<IncomingRequest[]> {
  const body = await readJson<{ requests: IncomingRequest[] }>(
    await get(
      `/api/tste/me/support-requests?datasetId=${encodeURIComponent(datasetId)}`,
      signal,
    ),
    "fetch requests",
  );
  return body.requests;
}

export function answerMyRequest(
  requestId: string,
  response: "accept" | "decline",
  options: { confirmSlot?: boolean; expectedRevision?: number } = {},
): Promise<IncomingRequest> {
  return send(
    "POST",
    `/api/tste/me/support-requests/${encodeURIComponent(requestId)}/answer`,
    {
      response,
      ...(options.confirmSlot ? { confirmSlot: true } : {}),
      ...(options.expectedRevision
        ? { expectedRevision: options.expectedRevision }
        : {}),
    },
    "answer request",
  );
}

/** The person takes back their own acceptance (ADR-024). Released once; kept for the trail. */
export function revokeMyRequest(
  requestId: string,
  expectedRevision?: number,
): Promise<IncomingRequest> {
  return send(
    "POST",
    `/api/tste/me/support-requests/${encodeURIComponent(requestId)}/revoke`,
    expectedRevision ? { expectedRevision } : {},
    "revoke acceptance",
  );
}

export async function fetchMyDecisions(
  datasetId: string,
  signal?: AbortSignal,
): Promise<MyDecision[]> {
  const body = await readJson<{ decisions: MyDecision[] }>(
    await get(
      `/api/tste/me/decisions?datasetId=${encodeURIComponent(datasetId)}`,
      signal,
    ),
    "fetch my decisions",
  );
  return body.decisions;
}

export async function fetchMyActivity(
  signal?: AbortSignal,
): Promise<AuditEvent[]> {
  const body = await readJson<{ events: AuditEvent[] }>(
    await get("/api/tste/me/activity?limit=30", signal),
    "fetch activity",
  );
  return body.events;
}

export function sendSupportRequest(
  runId: string,
  input: {
    offerId: string;
    roleId: string;
    hoursPerWeek: number;
    purpose?: SupportPurpose | null;
    neededBy?: string | null;
  },
): Promise<RunSupportRequest> {
  return send(
    "POST",
    `/api/tste/scenarios/${encodeURIComponent(runId)}/support-requests`,
    input,
    "send support request",
  );
}

/** The sender takes a request back. Only they may; to anyone else it does not exist (404). */
export function withdrawSupportRequest(
  runId: string,
  requestId: string,
  expectedRevision?: number,
): Promise<RunSupportRequest> {
  return send(
    "POST",
    `/api/tste/scenarios/${encodeURIComponent(runId)}/support-requests/${encodeURIComponent(requestId)}/withdraw`,
    // With the revision read, an answer that arrived since is not overwritten (409).
    expectedRevision ? { expectedRevision } : {},
    "withdraw support request",
  );
}

export async function fetchRunSupportRequests(
  runId: string,
  signal?: AbortSignal,
): Promise<RunSupportRequest[]> {
  const body = await readJson<{ requests: RunSupportRequest[] }>(
    await get(
      `/api/tste/scenarios/${encodeURIComponent(runId)}/support-requests`,
      signal,
    ),
    "fetch run requests",
  );
  return body.requests;
}

export function saveRoleCard(
  datasetId: string,
  roleId: string,
  form: RoleCardForm,
): Promise<ProjectOverview> {
  return send(
    "PUT",
    `/api/tste/datasets/${encodeURIComponent(datasetId)}/roles/${encodeURIComponent(roleId)}`,
    form,
    "save role card",
  );
}
