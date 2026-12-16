export type BlockKind =
  | "goal_and_context"
  | "my_assignments"
  | "decisions"
  | "must_read"
  | "review_method";
export type ItemKind = "knowledge" | "work";
export type ReasonCode =
  "KNOWLEDGE_REUSE" | "TASK_SKILL_RELEVANCE" | "PROJECT_ONBOARDING";

export interface EvidenceRef {
  sourceRef: string;
  title: string;
  version: string;
  updatedAt: string;
}

export interface BriefItem {
  text: string;
  evidence: EvidenceRef;
  accessScope: string;
}

export interface BriefBlock {
  kind: BlockKind;
  title: string;
  items: BriefItem[];
  unknown: boolean;
  note: string | null;
}

export interface BriefView {
  projectId: string;
  projectName: string;
  blocks: BriefBlock[];
  unknownFields: BlockKind[];
  policyVersion: string;
  asOf: string;
  accessScope: string;
  dataClass: "synthetic";
  mode: "shadow";
  disclaimer: string;
}

export interface Recommendation {
  recommendationId: string;
  itemKind: ItemKind;
  projectId: string;
  targetRef: string;
  title: string;
  itemLabel: string;
  reuseStatus: string | null;
  reasonCodes: ReasonCode[];
  reasonText: string;
  taskId: string | null;
  taskTitle: string | null;
  evidence: EvidenceRef[];
  permissionScope: string;
  expiresAt: string | null;
}

export interface RecommendationList {
  projectId: string;
  items: Recommendation[];
  hasMore: boolean;
  /** What the member marked as wrong and so set aside. Theirs alone; it can be brought back. */
  hidden?: Recommendation[];
  policyVersion: string;
  asOf: string;
  dataClass: "synthetic";
  mode: "shadow";
  disclaimer: string;
}

export interface Explanation {
  recommendation: Recommendation;
  why: string[];
  unknownFields: string[];
  policyVersion: string;
  asOf: string;
  disclaimer: string;
}

export interface ProjectLabel {
  projectId: string;
  name: string;
}

export interface ProjectList {
  projects: ProjectLabel[];
  disclaimer: string;
}

export type FeedbackLabel = "useful" | "not_needed" | "wrong_info";

export interface FeedbackEntry {
  recommendationId: string;
  label: FeedbackLabel;
}

export interface FeedbackList {
  projectId: string;
  entries: FeedbackEntry[];
  dataClass: "synthetic";
}

export interface TciSettings {
  shownKinds: ItemKind[];
}

export type AssetKind = "document" | "template" | "agent";

/** One asset a member may reuse in one of their own projects (UI-26). Metadata only, no file. */
export interface LibraryAsset {
  assetId: string;
  projectId: string;
  projectName: string;
  name: string;
  kind: AssetKind;
  itemLabel: string;
  reuseStatus: string;
  evidence: EvidenceRef;
  expiresAt: string | null;
  permissionScope: string;
}

/** Only what this member may reuse: what they may not is neither listed nor counted. */
export interface AssetLibrary {
  items: LibraryAsset[];
  policyVersion: string;
  asOf: string;
  dataClass: "synthetic";
  mode: "shadow";
  disclaimer: string;
}

export interface TciFeatures {
  tci: boolean;
}

// ---- demo identity (ADR-016 is not decided; this is a claim, not a login) -------------------

export const DEMO_MEMBERS: readonly { id: string; label: string }[] = [
  { id: "member-demo-01", label: "メンバー 01（デモ）" },
  { id: "member-demo-02", label: "メンバー 02（デモ）" },
  { id: "member-demo-03", label: "メンバー 03（デモ）" },
  { id: "member-demo-04", label: "メンバー 04（デモ）" },
];

const ACTOR_KEY = "tci-actor";
const IDENTITY_EVENT = "tci-identity-change";
const DEFAULT_ACTOR = "member-demo-01";

export function getTciActor(): string {
  if (typeof window === "undefined") return DEFAULT_ACTOR;
  try {
    const stored = window.sessionStorage.getItem(ACTOR_KEY)?.trim();
    return stored ? stored : DEFAULT_ACTOR;
  } catch {
    return DEFAULT_ACTOR;
  }
}

export function setTciActor(actor: string): void {
  try {
    window.sessionStorage.setItem(ACTOR_KEY, actor.trim());
  } catch {
    // storage unavailable: the default stays in effect
  }
  window.dispatchEvent(new Event(IDENTITY_EVENT));
}

export function subscribeTciIdentity(onChange: () => void): () => void {
  window.addEventListener(IDENTITY_EVENT, onChange);
  window.addEventListener("storage", onChange);
  return () => {
    window.removeEventListener(IDENTITY_EVENT, onChange);
    window.removeEventListener("storage", onChange);
  };
}

function identityHeaders(): Record<string, string> {
  return { "X-TCI-Actor": getTciActor(), "X-TCI-Role": "member" };
}

// ---- requests ----------------------------------------------------------------------------

export class TciApiError extends Error {
  readonly status: number;
  readonly code: string | null;

  constructor(what: string, status: number, code: string | null) {
    super(`Failed to ${what}`);
    this.status = status;
    this.code = code;
  }
}

/** What a person should read when a request fails. Never echoes server detail. */
export function tciErrorText(error: unknown, fallback: string): string {
  if (error instanceof TciApiError) {
    if (error.code === "TCI_AUTH_NOT_CONFIGURED") {
      return "この環境では本人確認がまだ設定されていないため、チームの文脈は使えません。";
    }
    if (error.code === "TCI_ONBOARDING_LIMIT") {
      return "自分で足せる項目は、1 つの案件に 10 個までです。";
    }
    if (error.status === 404) return "見つかりませんでした。";
    if (error.status === 403)
      return "このロールには、この操作は許可されていません。";
    if (error.status === 401) return "操作者IDを指定してください。";
  }
  return fallback;
}

async function failure(res: Response, what: string): Promise<TciApiError> {
  let code: string | null = null;
  try {
    const body = (await res.json()) as { error?: { code?: string } };
    code = body.error?.code ?? null;
  } catch {
    // body is not JSON
  }
  return new TciApiError(what, res.status, code);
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

function send(
  method: "PUT",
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
    method,
    signal,
  });
}

const BASE = "/api/tci";

export async function fetchTciFeatures(
  signal?: AbortSignal,
): Promise<TciFeatures> {
  try {
    const res = await fetch("/api/tci/features", { signal });
    if (!res.ok) return { tci: false };
    const body = (await res.json()) as Partial<TciFeatures>;
    return { tci: body.tci === true };
  } catch {
    return { tci: false };
  }
}

export async function fetchTciProjects(
  signal?: AbortSignal,
): Promise<ProjectList> {
  return readJson<ProjectList>(
    await get(`${BASE}/me/projects`, signal),
    "fetch projects",
  );
}

export async function fetchTciAssets(
  signal?: AbortSignal,
): Promise<AssetLibrary> {
  return readJson<AssetLibrary>(
    await get(`${BASE}/me/assets`, signal),
    "fetch assets",
  );
}

export async function fetchTciBrief(
  projectId: string,
  signal?: AbortSignal,
): Promise<BriefView> {
  return readJson<BriefView>(
    await get(
      `${BASE}/projects/${encodeURIComponent(projectId)}/brief`,
      signal,
    ),
    "fetch brief",
  );
}

export async function fetchTciRecommendations(
  projectId: string,
  signal?: AbortSignal,
): Promise<RecommendationList> {
  return readJson<RecommendationList>(
    await get(
      `${BASE}/projects/${encodeURIComponent(projectId)}/recommendations`,
      signal,
    ),
    "fetch recommendations",
  );
}

export async function fetchTciExplanation(
  recommendationId: string,
  signal?: AbortSignal,
): Promise<Explanation> {
  return readJson<Explanation>(
    await get(
      `${BASE}/recommendations/${encodeURIComponent(recommendationId)}/explanation`,
      signal,
    ),
    "fetch explanation",
  );
}

export async function fetchTciFeedback(
  projectId: string,
  signal?: AbortSignal,
): Promise<FeedbackList> {
  return readJson<FeedbackList>(
    await get(
      `${BASE}/projects/${encodeURIComponent(projectId)}/feedback`,
      signal,
    ),
    "fetch feedback",
  );
}

export async function putTciFeedback(
  recommendationId: string,
  label: FeedbackLabel,
  signal?: AbortSignal,
): Promise<FeedbackEntry> {
  return readJson<FeedbackEntry>(
    await send(
      "PUT",
      `${BASE}/recommendations/${encodeURIComponent(recommendationId)}/feedback`,
      { label },
      signal,
    ),
    "save feedback",
  );
}

/** Takes back the member's reaction to one item. Nothing left to take back is not an error. */
export async function deleteTciFeedback(
  recommendationId: string,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(
    `${BASE}/recommendations/${encodeURIComponent(recommendationId)}/feedback`,
    {
      headers: { Accept: "application/json", ...identityHeaders() },
      method: "DELETE",
      signal,
    },
  );
  if (!res.ok) throw await failure(res, "take back feedback");
}

/** Takes back every reaction the member has given. Only theirs. */
export async function deleteAllTciFeedback(
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(`${BASE}/me/feedback`, {
    headers: { Accept: "application/json", ...identityHeaders() },
    method: "DELETE",
    signal,
  });
  if (!res.ok) throw await failure(res, "take back all feedback");
}

export async function fetchTciSettings(
  signal?: AbortSignal,
): Promise<TciSettings> {
  return readJson<TciSettings>(
    await get(`${BASE}/me/settings`, signal),
    "fetch settings",
  );
}

export async function putTciSettings(
  shownKinds: ItemKind[],
  signal?: AbortSignal,
): Promise<TciSettings> {
  return readJson<TciSettings>(
    await send("PUT", `${BASE}/me/settings`, { shownKinds }, signal),
    "save settings",
  );
}

// ---- the member's own 30-day plan on a project ---------------------------------------------

export type OnboardingPhaseId =
  "days_1_3" | "days_4_7" | "days_8_14" | "days_15_30";

export interface OnboardingItem {
  itemId: string;
  origin: "project" | "own";
  label: string;
  detail: string | null;
  evidence: EvidenceRef[];
  done: boolean;
}

export interface OnboardingPhase {
  phase: OnboardingPhaseId;
  firstDay: number;
  lastDay: number;
  current: boolean;
  items: OnboardingItem[];
  note: string | null;
}

export interface OnboardingPlan {
  projectId: string;
  projectName: string;
  joinedOn: string;
  dayNumber: number | null;
  withinWindow: boolean;
  phases: OnboardingPhase[];
  ownItemsLeft: number;
  policyVersion: string;
  asOf: string;
  note: string;
  accessScope: string;
  dataClass: "synthetic";
  mode: "shadow";
  disclaimer: string;
}

export const ONBOARDING_OWN_TEXT_MAX = 80;

/** A new id for an item of the member's own: "own-" and 16 hex digits, chosen here. */
export function newOwnItemId(): string {
  const bytes = new Uint8Array(8);
  crypto.getRandomValues(bytes);
  return `own-${Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("")}`;
}

function onboardingUrl(projectId: string, tail = ""): string {
  return `${BASE}/projects/${encodeURIComponent(projectId)}/onboarding${tail}`;
}

export async function fetchTciOnboarding(
  projectId: string,
  signal?: AbortSignal,
): Promise<OnboardingPlan> {
  return readJson<OnboardingPlan>(
    await get(onboardingUrl(projectId), signal),
    "fetch onboarding",
  );
}

export async function putTciOnboardingCheck(
  projectId: string,
  itemId: string,
  done: boolean,
  signal?: AbortSignal,
): Promise<OnboardingPlan> {
  return readJson<OnboardingPlan>(
    await send(
      "PUT",
      onboardingUrl(projectId, `/items/${encodeURIComponent(itemId)}`),
      { done },
      signal,
    ),
    "save onboarding check",
  );
}

export async function putTciOnboardingOwnItem(
  projectId: string,
  itemId: string,
  item: { phase: OnboardingPhaseId; text: string },
  signal?: AbortSignal,
): Promise<OnboardingPlan> {
  return readJson<OnboardingPlan>(
    await send(
      "PUT",
      onboardingUrl(projectId, `/own-items/${encodeURIComponent(itemId)}`),
      item,
      signal,
    ),
    "save onboarding item",
  );
}

async function deleteOnboarding(
  url: string,
  what: string,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(url, {
    headers: { Accept: "application/json", ...identityHeaders() },
    method: "DELETE",
    signal,
  });
  if (!res.ok) throw await failure(res, what);
}

export function deleteTciOnboardingOwnItem(
  projectId: string,
  itemId: string,
  signal?: AbortSignal,
): Promise<void> {
  return deleteOnboarding(
    onboardingUrl(projectId, `/own-items/${encodeURIComponent(itemId)}`),
    "remove onboarding item",
    signal,
  );
}

/** Takes back every check and every item of the member's own on this project. */
export function resetTciOnboarding(
  projectId: string,
  signal?: AbortSignal,
): Promise<void> {
  return deleteOnboarding(onboardingUrl(projectId), "reset onboarding", signal);
}
