// The member's own Growth Studio profile (ADR-022 P-1). Every call answers for the caller alone.

export interface GrowthFeatures {
  growth: boolean;
}

export async function fetchGrowthFeatures(
  signal?: AbortSignal,
): Promise<GrowthFeatures> {
  try {
    const res = await fetch("/api/growth/features", { signal });
    if (!res.ok) return { growth: false };
    const body = (await res.json()) as Partial<GrowthFeatures>;
    return { growth: body.growth === true };
  } catch {
    return { growth: false };
  }
}

// ---- demo identity (ADR-016 is not decided; this is a claim, not a login) -------------------

export const DEMO_MEMBERS: readonly { id: string; label: string }[] = [
  { id: "member-demo-01", label: "メンバー 01（デモ）" },
  { id: "member-demo-02", label: "メンバー 02（デモ）" },
];

// The same demo claim as the Learning Journal, so one switch covers both screens.
const ACTOR_KEY = "journal-actor";
const DEFAULT_ACTOR = "member-demo-01";

export function getGrowthActor(): string {
  if (typeof window === "undefined") return DEFAULT_ACTOR;
  try {
    const stored = window.sessionStorage.getItem(ACTOR_KEY)?.trim();
    return stored ? stored : DEFAULT_ACTOR;
  } catch {
    return DEFAULT_ACTOR;
  }
}

export function setGrowthActor(actor: string): void {
  try {
    window.sessionStorage.setItem(ACTOR_KEY, actor.trim());
  } catch {
    // storage unavailable: the default stays in effect
  }
}

function identityHeaders(): Record<string, string> {
  return { "X-Growth-Actor": getGrowthActor(), "X-Growth-Role": "member" };
}

// ---- types ---------------------------------------------------------------------------------

export const MAX_LINE = 200;
export const MAX_FOCUS = 5;
export const MAX_EXPERIENCES = 10;
export const MAX_OPPORTUNITIES = 10;

export type SupportMode = "challenge" | "structured_support";

export interface ProfileBody {
  supportMode: SupportMode | null;
  focus: string[];
  experiences: string[];
  chosenOpportunities: string[];
}

export interface GrowthProfile extends ProfileBody {
  createdAt: string;
  updatedAt: string;
}

export interface GrowthViewData {
  profile: GrowthProfile | null;
  retentionDays: number;
  note: string;
}

export interface GrowthExport {
  format: "growth-export-v1";
  exportedAt: string;
  profile: GrowthProfile | null;
}

// ---- requests ------------------------------------------------------------------------------

export class GrowthApiError extends Error {
  readonly status: number;
  readonly code: string | null;

  constructor(what: string, status: number, code: string | null) {
    super(`Failed to ${what}`);
    this.status = status;
    this.code = code;
  }
}

/** What a person should read when a request fails. Never echoes server detail. */
export function growthErrorText(error: unknown, fallback: string): string {
  if (error instanceof GrowthApiError) {
    if (error.code === "GROWTH_AUTH_NOT_CONFIGURED") {
      return "この環境では本人確認がまだ設定されていないため、成長の記録は使えません。";
    }
    if (error.status === 403) return "この操作は許可されていません。";
    if (error.status === 422) return "入力内容を確認してください。";
    if (error.status === 401) return "操作者IDを指定してください。";
  }
  return fallback;
}

async function failure(res: Response, what: string): Promise<GrowthApiError> {
  let code: string | null = null;
  try {
    const body = (await res.json()) as { error?: { code?: string } };
    code = body.error?.code ?? null;
  } catch {
    // body is not JSON
  }
  return new GrowthApiError(what, res.status, code);
}

async function readJson<T>(res: Response, what: string): Promise<T> {
  if (!res.ok) throw await failure(res, what);
  return (await res.json()) as T;
}

function call(
  method: "GET" | "PUT" | "DELETE",
  url: string,
  body?: unknown,
  signal?: AbortSignal,
): Promise<Response> {
  return fetch(url, {
    ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    headers: {
      Accept: "application/json",
      ...(body === undefined ? {} : { "Content-Type": "application/json" }),
      ...identityHeaders(),
    },
    method,
    signal,
  });
}

const BASE = "/api/growth/me";

export async function fetchProfile(
  signal?: AbortSignal,
): Promise<GrowthViewData> {
  return readJson(
    await call("GET", `${BASE}/profile`, undefined, signal),
    "load profile",
  );
}

export async function saveProfile(body: ProfileBody): Promise<GrowthProfile> {
  return readJson(await call("PUT", `${BASE}/profile`, body), "save profile");
}

export async function deleteProfile(): Promise<void> {
  const res = await call("DELETE", `${BASE}/profile`);
  if (!res.ok) throw await failure(res, "delete profile");
}

export async function fetchExport(): Promise<GrowthExport> {
  return readJson(await call("GET", `${BASE}/export`), "export profile");
}

/** One line per entry: blank lines go, and the same line twice is kept once. */
export function toLines(text: string): string[] {
  const seen = new Set<string>();
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    if (line) seen.add(line);
  }
  return [...seen];
}
