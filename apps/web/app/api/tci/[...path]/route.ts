import { NextResponse } from "next/server";

import { proxyTci } from "../../../../lib/server/tci-proxy";

export const dynamic = "force-dynamic";

// Exactly the endpoints the screen uses, and only reads. Nothing else under /tci (the audit
// included) is reachable from the browser.
const ALLOWED: { method: string; pattern: RegExp }[] = [
  { method: "GET", pattern: /^me\/projects$/ },
  { method: "GET", pattern: /^projects\/[\w-]+\/brief$/ },
  { method: "GET", pattern: /^projects\/[\w-]+\/recommendations$/ },
  { method: "GET", pattern: /^recommendations\/[\w-]+\/explanation$/ },
];

async function forward(
  request: Request,
  context: { params: Promise<{ path: string[] }> },
) {
  const { path } = await context.params;
  const joined = path.join("/");
  if (
    !ALLOWED.some((a) => a.method === request.method && a.pattern.test(joined))
  ) {
    return NextResponse.json({ error: { code: "NOT_FOUND" } }, { status: 404 });
  }
  const target = `/api/v1/tci/${path.map(encodeURIComponent).join("/")}${new URL(request.url).search}`;
  return proxyTci(request, target);
}

export const GET = forward;
