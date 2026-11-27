import { NextResponse } from "next/server";

// ADR-016 stage 3. In "oidc" mode the browser never decides who it is: the session lives in an
// httpOnly cookie, this server turns it into a bearer token, and whatever identity headers the
// browser sent are dropped. In "demo" mode (never in production) the old claim headers pass.

export type Context = "tste" | "dfi" | "tci";
export type Env = Record<string, string | undefined>;

export const SESSION_COOKIE = "nc_session";
const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

export function authMode(
  context: Context,
  env: Env = process.env,
): "oidc" | "demo" {
  const raw = (env[`NETWORK_COMPASS_${context.toUpperCase()}_AUTH`] ?? "")
    .trim()
    .toLowerCase();
  return raw === "oidc" ? "oidc" : "demo";
}

export function sessionToken(request: Request): string | null {
  const header = request.headers.get("cookie") ?? "";
  for (const part of header.split(";")) {
    const [name, ...rest] = part.trim().split("=");
    if (name === SESSION_COOKIE) {
      const value = rest.join("=").trim();
      // A bearer token is three base64url segments; anything else is not one.
      return /^[\w-]+\.[\w-]+\.[\w-]+$/.test(value) ? value : null;
    }
  }
  return null;
}

function allowedOrigins(request: Request, env: Env): Set<string> {
  const origins = new Set([new URL(request.url).origin]);
  for (const o of (env.NETWORK_COMPASS_ALLOWED_ORIGINS ?? "").split(",")) {
    if (o.trim()) origins.add(o.trim());
  }
  return origins;
}

/** A state-changing request must come from this site. Missing Origin is refused. */
export function originRefusal(
  request: Request,
  env: Env = process.env,
): NextResponse | null {
  if (SAFE_METHODS.has(request.method.toUpperCase())) return null;
  const origin = request.headers.get("origin");
  if (origin && allowedOrigins(request, env).has(origin)) return null;
  return NextResponse.json(
    { error: { code: "ORIGIN_NOT_ALLOWED" } },
    { status: 403 },
  );
}

/**
 * The headers to send to the API. The role may be chosen only among the granted ones, and the API
 * checks that; an actor header is never forwarded in oidc mode.
 */
export function identityHeaders(
  request: Request,
  context: Context,
  env: Env = process.env,
): Record<string, string> | null {
  const roleName = `x-${context}-role`;
  const actorName = `x-${context}-actor`;
  const headers: Record<string, string> = {};
  if (authMode(context, env) === "oidc") {
    const token = sessionToken(request);
    if (token) headers["authorization"] = `Bearer ${token}`;
    const role = request.headers.get(roleName);
    if (role) headers[roleName] = role;
    return headers;
  }
  if (env.NODE_ENV === "production") return null;
  for (const name of [roleName, actorName]) {
    const value = request.headers.get(name);
    if (value) headers[name] = value;
  }
  return headers;
}

export function refusedInProduction(): NextResponse {
  return NextResponse.json(
    { error: { code: "AUTH_NOT_CONFIGURED" } },
    { status: 401 },
  );
}

export function sessionCookieClear(
  env: Env = process.env,
): string {
  const secure = env.NODE_ENV === "production" ? "; Secure" : "";
  return `${SESSION_COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0${secure}`;
}
