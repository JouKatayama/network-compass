import { NextResponse } from "next/server";

import { loginConfig, startLogin } from "../../../../lib/server/oidc-login";

export const dynamic = "force-dynamic";

// Starts the sign-in: sends the browser to the identity provider. Only exists when a context uses
// oidc and the whole flow is configured; otherwise it is as if the route were not there.
export function GET(request: Request) {
  const config = loginConfig();
  if (config === null) {
    return NextResponse.json(
      { error: { code: "LOGIN_NOT_CONFIGURED" } },
      { status: 404 },
    );
  }
  const returnTo = new URL(request.url).searchParams.get("returnTo");
  const { location, cookies } = startLogin(config, returnTo);
  const response = NextResponse.redirect(location, 302);
  for (const cookie of cookies) response.headers.append("set-cookie", cookie);
  return response;
}
