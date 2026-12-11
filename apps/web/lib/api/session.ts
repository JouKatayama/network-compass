export interface SessionStatus {
  login: boolean;
  signedIn: boolean;
}

const NOT_AVAILABLE: SessionStatus = { login: false, signedIn: false };

/** Anything unexpected means "no sign-in here": the button only appears on a clear yes. */
export async function fetchSessionStatus(
  signal?: AbortSignal,
): Promise<SessionStatus> {
  try {
    const response = await fetch("/api/session/status", {
      headers: { Accept: "application/json" },
      signal,
    });
    if (!response.ok) return NOT_AVAILABLE;
    const body: unknown = await response.json();
    if (typeof body !== "object" || body === null) return NOT_AVAILABLE;
    const { login, signedIn } = body as Record<string, unknown>;
    return {
      login: login === true,
      signedIn: login === true && signedIn === true,
    };
  } catch {
    return NOT_AVAILABLE;
  }
}

export async function signOut(): Promise<boolean> {
  try {
    const response = await fetch("/api/session/logout", { method: "POST" });
    return response.ok;
  } catch {
    return false;
  }
}

export type LoginErrorCode = "denied" | "state" | "exchange";
const LOGIN_ERRORS: readonly string[] = ["denied", "state", "exchange"];

/** The short reason the sign-in route puts on the address when it fails; anything else is ignored. */
export function loginErrorFrom(search: string): LoginErrorCode | null {
  const value = new URLSearchParams(search).get("login_error");
  return value !== null && LOGIN_ERRORS.includes(value)
    ? (value as LoginErrorCode)
    : null;
}
