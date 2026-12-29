import { createHash, randomBytes, timingSafeEqual } from "node:crypto";

import {
  SESSION_COOKIE,
  authMode,
  type Context,
  type Env,
} from "./identity-forward";

const CONTEXTS: readonly Context[] = [
  "tste",
  "dfi",
  "tci",
  "journal",
  "growth",
];

// ADR-016 stage 3: sign-in with the authorization code flow and PKCE. This server (the BFF) takes
// the code, trades it for a token, and keeps the token in an httpOnly cookie. The browser never
// sees the token, and the API checks its signature; nothing here decides who anybody is.

export const LOGIN_COOKIE = "nc_login";
const LOGIN_COOKIE_PATH = "/api/session";
const LOGIN_TTL_SECONDS = 600;
const MIN_SESSION_SECONDS = 60;
const MAX_SESSION_SECONDS = 8 * 3600;
// Browsers keep a cookie to about 4096 bytes in all; the name and attributes take some of it.
const MAX_TOKEN_CHARS = 3800;
const MAX_RESPONSE_CHARS = 16 * 1024;
const TOKEN_TIMEOUT_MS = 5000;
const TOKEN_SHAPE = /^[\w-]+\.[\w-]+\.[\w-]+$/;
const LOGIN_COOKIE_SHAPE = /^[\w-]{20,128}\.[\w-]{43,128}\.[\w-]*$/;

export interface LoginConfig {
  authorizeUrl: string;
  tokenUrl: string;
  clientId: string;
  redirectUri: string;
  scope: string;
  clientSecret: string;
}

export type LoginFailure = "denied" | "state" | "exchange";

export interface LoginResult {
  location: string;
  cookies: string[];
}

function base64url(data: Buffer): string {
  return data.toString("base64url");
}

function urlAllowed(raw: string, env: Env): boolean {
  let url: URL;
  try {
    url = new URL(raw);
  } catch {
    return false;
  }
  if (url.username || url.password || url.hash) return false;
  if (url.protocol === "https:") return true;
  // Plain http is for a local fake provider, never for production.
  return (
    url.protocol === "http:" &&
    env.NODE_ENV !== "production" &&
    ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname)
  );
}

/** null unless a context uses oidc and every piece of the flow is configured. */
export function loginConfig(env: Env = process.env): LoginConfig | null {
  // Any of the five contexts on oidc needs a way in (NFR-SEC-09), not only TSTE or DFI.
  if (!CONTEXTS.some((context) => authMode(context, env) === "oidc")) {
    return null;
  }
  const get = (name: string) =>
    (env[`NETWORK_COMPASS_OIDC_${name}`] ?? "").trim();
  const config: LoginConfig = {
    authorizeUrl: get("AUTHORIZE_URL"),
    tokenUrl: get("TOKEN_URL"),
    clientId: get("CLIENT_ID"),
    redirectUri: get("REDIRECT_URI"),
    scope: get("SCOPE") || "openid",
    clientSecret: get("CLIENT_SECRET"),
  };
  if (!config.clientId) return null;
  for (const url of [
    config.authorizeUrl,
    config.tokenUrl,
    config.redirectUri,
  ]) {
    if (!urlAllowed(url, env)) return null;
  }
  return config;
}

/** Only a path on this site. Anything else (another host, //host, a backslash) becomes "/". */
export function safeReturnTo(raw: string | null | undefined): string {
  if (
    !raw ||
    raw.length > 200 ||
    !raw.startsWith("/") ||
    raw.startsWith("//") ||
    raw.startsWith("/api/session")
  ) {
    return "/";
  }
  for (const char of raw) {
    const code = char.charCodeAt(0);
    if (char === "\\" || code < 32 || code === 127) return "/";
  }
  return raw;
}

function cookieAttributes(env: Env, path: string, maxAge: number): string {
  const secure = env.NODE_ENV === "production" ? "; Secure" : "";
  return `Path=${path}; HttpOnly; SameSite=Lax; Max-Age=${maxAge}${secure}`;
}

function clearLoginCookie(env: Env): string {
  return `${LOGIN_COOKIE}=; ${cookieAttributes(env, LOGIN_COOKIE_PATH, 0)}`;
}

function readCookie(request: Request, name: string): string | null {
  for (const part of (request.headers.get("cookie") ?? "").split(";")) {
    const [key, ...rest] = part.trim().split("=");
    if (key === name) return rest.join("=").trim();
  }
  return null;
}

export function startLogin(
  config: LoginConfig,
  returnTo: string | null | undefined,
  env: Env = process.env,
): LoginResult {
  const state = base64url(randomBytes(24));
  const verifier = base64url(randomBytes(48));
  const challenge = base64url(createHash("sha256").update(verifier).digest());
  const url = new URL(config.authorizeUrl);
  url.searchParams.set("response_type", "code");
  url.searchParams.set("client_id", config.clientId);
  url.searchParams.set("redirect_uri", config.redirectUri);
  url.searchParams.set("scope", config.scope);
  url.searchParams.set("state", state);
  url.searchParams.set("code_challenge", challenge);
  url.searchParams.set("code_challenge_method", "S256");
  const back = base64url(Buffer.from(safeReturnTo(returnTo)));
  return {
    location: url.toString(),
    cookies: [
      `${LOGIN_COOKIE}=${state}.${verifier}.${back}; ${cookieAttributes(env, LOGIN_COOKIE_PATH, LOGIN_TTL_SECONDS)}`,
    ],
  };
}

function sameString(a: string, b: string): boolean {
  const x = Buffer.from(a);
  const y = Buffer.from(b);
  return x.length === y.length && timingSafeEqual(x, y);
}

function failure(
  reason: LoginFailure,
  config: LoginConfig,
  env: Env,
): LoginResult {
  const home = new URL("/", config.redirectUri);
  home.searchParams.set("login_error", reason);
  return { location: home.toString(), cookies: [clearLoginCookie(env)] };
}

interface Exchanged {
  token: string;
  seconds: number;
}

async function exchangeCode(
  config: LoginConfig,
  code: string,
  verifier: string,
  fetchImpl: typeof fetch,
): Promise<Exchanged | null> {
  const body = new URLSearchParams({
    grant_type: "authorization_code",
    code,
    redirect_uri: config.redirectUri,
    client_id: config.clientId,
    code_verifier: verifier,
  });
  if (config.clientSecret) body.set("client_secret", config.clientSecret);
  let text: string;
  try {
    const response = await fetchImpl(config.tokenUrl, {
      method: "POST",
      headers: {
        accept: "application/json",
        "content-type": "application/x-www-form-urlencoded",
      },
      body,
      redirect: "error",
      signal: AbortSignal.timeout(TOKEN_TIMEOUT_MS),
    });
    if (!response.ok) return null;
    text = await response.text();
  } catch {
    return null;
  }
  if (text.length > MAX_RESPONSE_CHARS) return null;
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    return null;
  }
  if (typeof parsed !== "object" || parsed === null) return null;
  const {
    access_token: token,
    expires_in: expires,
    token_type: type,
  } = parsed as Record<string, unknown>;
  if (typeof type === "string" && type.toLowerCase() !== "bearer") return null;
  if (
    typeof token !== "string" ||
    token.length > MAX_TOKEN_CHARS ||
    !TOKEN_SHAPE.test(token)
  ) {
    return null;
  }
  // No lifetime means no session: a token that never says when it ends is not kept.
  if (
    typeof expires !== "number" ||
    !Number.isFinite(expires) ||
    expires <= 0
  ) {
    return null;
  }
  const seconds = Math.min(
    MAX_SESSION_SECONDS,
    Math.max(MIN_SESSION_SECONDS, Math.floor(expires)),
  );
  return { token, seconds };
}

/** Always a redirect: back to the page that asked, or to "/" with a short reason. */
export async function finishLogin(
  request: Request,
  config: LoginConfig,
  env: Env = process.env,
  fetchImpl: typeof fetch = fetch,
): Promise<LoginResult> {
  const params = new URL(request.url).searchParams;
  if (params.get("error")) return failure("denied", config, env);
  const code = params.get("code") ?? "";
  const returned = params.get("state") ?? "";
  const stored = readCookie(request, LOGIN_COOKIE);
  if (
    !code ||
    code.length > 2048 ||
    !stored ||
    !LOGIN_COOKIE_SHAPE.test(stored)
  ) {
    return failure("state", config, env);
  }
  const [state, verifier, back] = stored.split(".");
  if (!returned || !sameString(returned, state))
    return failure("state", config, env);
  const exchanged = await exchangeCode(config, code, verifier, fetchImpl);
  if (exchanged === null) return failure("exchange", config, env);
  const origin = new URL(config.redirectUri).origin;
  const target = new URL(
    safeReturnTo(Buffer.from(back, "base64url").toString("utf8")),
    origin,
  );
  return {
    location: target.toString(),
    cookies: [
      `${SESSION_COOKIE}=${exchanged.token}; ${cookieAttributes(env, "/", exchanged.seconds)}`,
      clearLoginCookie(env),
    ],
  };
}
