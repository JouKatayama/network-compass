// The member's own Learning Journal (ADR-021 S-4b). Every call answers for the caller alone.

export interface JournalFeatures {
  journal: boolean;
}

export async function fetchJournalFeatures(
  signal?: AbortSignal,
): Promise<JournalFeatures> {
  try {
    const res = await fetch("/api/journal/features", { signal });
    if (!res.ok) return { journal: false };
    const body = (await res.json()) as Partial<JournalFeatures>;
    return { journal: body.journal === true };
  } catch {
    return { journal: false };
  }
}

// ---- demo identity (ADR-016 is not decided; this is a claim, not a login) -------------------

export const DEMO_MEMBERS: readonly { id: string; label: string }[] = [
  { id: "member-demo-01", label: "メンバー 01（デモ）" },
  { id: "member-demo-02", label: "メンバー 02（デモ）" },
];

const ACTOR_KEY = "journal-actor";
const DEFAULT_ACTOR = "member-demo-01";

export function getJournalActor(): string {
  if (typeof window === "undefined") return DEFAULT_ACTOR;
  try {
    const stored = window.sessionStorage.getItem(ACTOR_KEY)?.trim();
    return stored ? stored : DEFAULT_ACTOR;
  } catch {
    return DEFAULT_ACTOR;
  }
}

export function setJournalActor(actor: string): void {
  try {
    window.sessionStorage.setItem(ACTOR_KEY, actor.trim());
  } catch {
    // storage unavailable: the default stays in effect
  }
}

function identityHeaders(): Record<string, string> {
  return { "X-Journal-Actor": getJournalActor(), "X-Journal-Role": "member" };
}

// ---- types ---------------------------------------------------------------------------------

export const MAX_LEARNED = 1000;
export const MAX_NEXT_STEP = 500;

export interface JournalEntry {
  entryId: string;
  entryOn: string;
  learned: string;
  nextStep: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface JournalList {
  entries: JournalEntry[];
  maxEntries: number;
  retentionDays: number;
  note: string;
}

export interface EntryBody {
  entryOn: string;
  learned: string;
  nextStep?: string;
}

export interface JournalExport {
  format: "journal-export-v1";
  exportedAt: string;
  entries: JournalEntry[];
}

// ---- requests ------------------------------------------------------------------------------

export class JournalApiError extends Error {
  readonly status: number;
  readonly code: string | null;

  constructor(what: string, status: number, code: string | null) {
    super(`Failed to ${what}`);
    this.status = status;
    this.code = code;
  }
}

/** What a person should read when a request fails. Never echoes server detail. */
export function journalErrorText(error: unknown, fallback: string): string {
  if (error instanceof JournalApiError) {
    if (error.code === "JOURNAL_AUTH_NOT_CONFIGURED") {
      return "この環境では本人確認がまだ設定されていないため、ジャーナルは使えません。";
    }
    if (error.code === "JOURNAL_LIMIT_REACHED") {
      return "保存できるのは 500 件までです。不要な記録を削除してから書いてください。";
    }
    if (error.status === 404) return "その記録は見つかりませんでした。";
    if (error.status === 403) return "この操作は許可されていません。";
    if (error.status === 422) return "入力内容を確認してください。";
    if (error.status === 401) return "操作者IDを指定してください。";
  }
  return fallback;
}

async function failure(res: Response, what: string): Promise<JournalApiError> {
  let code: string | null = null;
  try {
    const body = (await res.json()) as { error?: { code?: string } };
    code = body.error?.code ?? null;
  } catch {
    // body is not JSON
  }
  return new JournalApiError(what, res.status, code);
}

async function readJson<T>(res: Response, what: string): Promise<T> {
  if (!res.ok) throw await failure(res, what);
  return (await res.json()) as T;
}

async function readNothing(res: Response, what: string): Promise<void> {
  if (!res.ok) throw await failure(res, what);
}

function call(
  method: "GET" | "POST" | "PUT" | "DELETE",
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

const BASE = "/api/journal/me";

export async function fetchEntries(signal?: AbortSignal): Promise<JournalList> {
  return readJson(
    await call("GET", `${BASE}/entries`, undefined, signal),
    "load entries",
  );
}

export async function createEntry(body: EntryBody): Promise<JournalEntry> {
  return readJson(await call("POST", `${BASE}/entries`, body), "save entry");
}

export async function updateEntry(
  entryId: string,
  body: EntryBody,
): Promise<JournalEntry> {
  return readJson(
    await call("PUT", `${BASE}/entries/${encodeURIComponent(entryId)}`, body),
    "save entry",
  );
}

export async function deleteEntry(entryId: string): Promise<void> {
  return readNothing(
    await call("DELETE", `${BASE}/entries/${encodeURIComponent(entryId)}`),
    "delete entry",
  );
}

export async function deleteAllEntries(): Promise<void> {
  return readNothing(
    await call("DELETE", `${BASE}/entries`),
    "delete all entries",
  );
}

export async function fetchExport(): Promise<JournalExport> {
  return readJson(await call("GET", `${BASE}/export`), "export entries");
}
