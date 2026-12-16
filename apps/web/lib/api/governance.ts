// UI-35 Governance & Audit: the administrator reads each context's audit trail and which optional
// features this deployment turned on. Read-only: there is no switch here, and nothing is changed.
// The trails hold codes only; where a context keeps a person's own record (Team Context's own
// 30-day plan and feedback, Journal, Growth Studio) not even who it was is shown, so the screen
// cannot be used to watch one person's private use.

export type AuditContext = "tste" | "dfi" | "tci" | "journal" | "growth";

export interface ContextInfo {
  id: AuditContext;
  label: string;
  /** The prefix of the context's demo identity headers (X-<prefix>-Role / -Actor). */
  header: string;
  /** A person's own record: the actor is not shown. */
  personal: boolean;
  /** Where the web side says whether the feature is on; null means always on. */
  features: { url: string; key: string } | null;
}

export const CONTEXTS: readonly ContextInfo[] = [
  {
    features: null,
    header: "TSTE",
    id: "tste",
    label: "チーム設計",
    personal: false,
  },
  {
    features: { key: "dfi", url: "/api/dfi/features" },
    header: "DFI",
    id: "dfi",
    label: "判断・業務継続",
    personal: false,
  },
  {
    features: { key: "tci", url: "/api/tci/features" },
    header: "TCI",
    id: "tci",
    label: "チーム・案件",
    // the member's own 30-day plan and feedback live here
    personal: true,
  },
  {
    features: { key: "journal", url: "/api/journal/features" },
    header: "Journal",
    id: "journal",
    label: "学びのジャーナル",
    personal: true,
  },
  {
    features: { key: "growth", url: "/api/growth/features" },
    header: "Growth",
    id: "growth",
    label: "成長のスタジオ",
    personal: true,
  },
];

export const AUDIT_LIMIT = 50;
const ADMIN_ACTOR = "admin-demo";

export interface AuditRow {
  occurredAt: string;
  role: string;
  action: string;
  outcome: "allowed" | "denied";
  detail: string | null;
  /** null for a personal record, where who it was is not shown. */
  actor: string | null;
}

export type AuditResult =
  | { state: "off" }
  | { state: "ok"; rows: AuditRow[] }
  | { state: "error"; status: number; code: string | null };

interface RawEvent {
  occurredAt: string;
  actorRole: string;
  actorId?: string | null;
  action: string;
  outcome: "allowed" | "denied";
  detail?: string | null;
}

export async function isOn(
  info: ContextInfo,
  signal?: AbortSignal,
): Promise<boolean> {
  if (info.features === null) return true;
  try {
    const res = await fetch(info.features.url, { signal });
    if (!res.ok) return false;
    const body = (await res.json()) as Record<string, unknown>;
    return body[info.features.key] === true;
  } catch {
    return false;
  }
}

export function toRow(info: ContextInfo, e: RawEvent): AuditRow {
  return {
    action: e.action,
    actor: info.personal ? null : (e.actorId ?? null),
    detail: e.detail ?? null,
    occurredAt: e.occurredAt,
    outcome: e.outcome,
    role: e.actorRole,
  };
}

export async function fetchAudit(
  info: ContextInfo,
  signal?: AbortSignal,
): Promise<AuditResult> {
  if (!(await isOn(info, signal))) return { state: "off" };
  const res = await fetch(`/api/${info.id}/audit?limit=${AUDIT_LIMIT}`, {
    headers: {
      Accept: "application/json",
      [`X-${info.header}-Actor`]: ADMIN_ACTOR,
      [`X-${info.header}-Role`]: "admin",
    },
    signal,
  });
  if (!res.ok) {
    let code: string | null = null;
    try {
      code =
        ((await res.json()) as { error?: { code?: string } }).error?.code ??
        null;
    } catch {
      // not JSON
    }
    return { code, state: "error", status: res.status };
  }
  const body = (await res.json()) as { events: RawEvent[] };
  return { rows: body.events.map((e) => toRow(info, e)), state: "ok" };
}

export function auditErrorText(status: number, code: string | null): string {
  if (code?.endsWith("AUTH_NOT_CONFIGURED"))
    return "この環境では本人確認がまだ設定されていないため、読めません。";
  if (status === 403) return "管理者のロールでないため、読めません。";
  if (status === 401) return "本人確認ができないため、読めません。";
  return "読み込みに失敗しました。";
}
