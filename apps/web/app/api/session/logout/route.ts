import { NextResponse } from "next/server";

import {
  originRefusal,
  sessionCookieClear,
} from "../../../../lib/server/identity-forward";

export const dynamic = "force-dynamic";

// Ends the browser's session by clearing the cookie. Revoking the token at the identity provider
// is stage 4, when there is a real one to call.
export function POST(request: Request) {
  const refused = originRefusal(request);
  if (refused) return refused;
  const response = NextResponse.json({ signedOut: true });
  response.headers.append("set-cookie", sessionCookieClear());
  return response;
}
