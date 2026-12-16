import { NextResponse } from "next/server";

import { proxyJournal } from "../../../../lib/server/journal-proxy";

export const dynamic = "force-dynamic";

// Exactly the endpoints the screen uses, all of them the caller's own. The audit has its own
// route (../audit, administrators only, UI-35), and nothing under /journal that is not listed here is reachable from the browser.
const ENTRY = /^me\/entries\/jr-[0-9a-f]{16}$/;

const ALLOWED: { method: string; pattern: RegExp }[] = [
  { method: "GET", pattern: /^me\/entries$/ },
  { method: "POST", pattern: /^me\/entries$/ },
  { method: "PUT", pattern: ENTRY },
  { method: "DELETE", pattern: ENTRY },
  { method: "DELETE", pattern: /^me\/entries$/ },
  { method: "GET", pattern: /^me\/export$/ },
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
  const target = `/api/v1/journal/${path.map(encodeURIComponent).join("/")}${new URL(request.url).search}`;
  if (request.method === "GET") return proxyJournal(request, target);
  if (request.method === "DELETE")
    return proxyJournal(request, target, { method: "DELETE" });
  return proxyJournal(request, target, {
    body: await request.text(),
    headers: { "Content-Type": "application/json" },
    method: request.method,
  });
}

export const GET = forward;
export const POST = forward;
export const PUT = forward;
export const DELETE = forward;
