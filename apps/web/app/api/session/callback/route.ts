import { NextResponse } from "next/server";

import { finishLogin, loginConfig } from "../../../../lib/server/oidc-login";

export const dynamic = "force-dynamic";

// Where the identity provider sends the browser back. Trades the code for a token and keeps the
// token in an httpOnly cookie; the browser is then sent on to the page it came from.
export async function GET(request: Request) {
  const config = loginConfig();
  if (config === null) {
    return NextResponse.json(
      { error: { code: "LOGIN_NOT_CONFIGURED" } },
      { status: 404 },
    );
  }
  const { location, cookies } = await finishLogin(request, config);
  const response = NextResponse.redirect(location, 302);
  for (const cookie of cookies) response.headers.append("set-cookie", cookie);
  response.headers.set("cache-control", "no-store");
  return response;
}
