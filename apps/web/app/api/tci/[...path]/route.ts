import { NextResponse } from "next/server";

import { proxyTci } from "../../../../lib/server/tci-proxy";

export const dynamic = "force-dynamic";

// Exactly the endpoints the screen uses. The audit is not among them: nothing under /tci that
// is not listed here is reachable from the browser. The only writes are a member's own feedback
// and display choice (PUT), and taking one reaction, or all of them, back (DELETE). All answer for the caller alone.
const ALLOWED: { method: string; pattern: RegExp }[] = [
  { method: "GET", pattern: /^me\/projects$/ },
  { method: "GET", pattern: /^projects\/[\w-]+\/brief$/ },
  { method: "GET", pattern: /^projects\/[\w-]+\/recommendations$/ },
  { method: "GET", pattern: /^recommendations\/[\w-]+\/explanation$/ },
  { method: "GET", pattern: /^projects\/[\w-]+\/feedback$/ },
  { method: "GET", pattern: /^me\/settings$/ },
  { method: "PUT", pattern: /^recommendations\/[\w-]+\/feedback$/ },
  { method: "PUT", pattern: /^me\/settings$/ },
  { method: "DELETE", pattern: /^recommendations\/[\w-]+\/feedback$/ },
  { method: "DELETE", pattern: /^me\/feedback$/ },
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
  if (request.method === "GET") return proxyTci(request, target);
  if (request.method === "DELETE")
    return proxyTci(request, target, { method: "DELETE" });
  return proxyTci(request, target, {
    body: await request.text(),
    headers: { "Content-Type": "application/json" },
    method: request.method,
  });
}

export const GET = forward;
export const PUT = forward;
export const DELETE = forward;
