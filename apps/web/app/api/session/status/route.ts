import { NextResponse } from "next/server";

import { sessionToken } from "../../../../lib/server/identity-forward";
import { loginConfig } from "../../../../lib/server/oidc-login";

export const dynamic = "force-dynamic";

// What the sign-in button needs, and nothing more: whether signing in is possible here, and whether
// this browser already holds a session. The token itself never leaves the cookie.
export function GET(request: Request) {
  const response = NextResponse.json({
    login: loginConfig() !== null,
    signedIn: sessionToken(request) !== null,
  });
  response.headers.set("cache-control", "no-store");
  return response;
}
