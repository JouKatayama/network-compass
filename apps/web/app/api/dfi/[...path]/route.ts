import { NextResponse } from "next/server";

import { auditTarget, badLimit } from "../../../../lib/server/audit-route";
import { proxyDfi } from "../../../../lib/server/dfi-proxy";

export const dynamic = "force-dynamic";

// Exactly the endpoints the screen uses. Nothing else under /dfi is reachable from the browser.
const ALLOWED: { method: string; pattern: RegExp }[] = [
  { method: "GET", pattern: /^requests$/ },
  { method: "GET", pattern: /^sources$/ },
  { method: "GET", pattern: /^tasks$/ },
  { method: "GET", pattern: /^analytics$/ },
  { method: "GET", pattern: /^policies$/ },
  { method: "GET", pattern: /^delegations$/ },
  { method: "POST", pattern: /^requests$/ },
  { method: "GET", pattern: /^requests\/[\w-]+$/ },
  { method: "GET", pattern: /^requests\/[\w-]+\/history$/ },
  {
    method: "POST",
    pattern:
      /^requests\/[\w-]+\/(submit|withdraw|cancel|resubmit|request-info|record-agreement|record-decline|escalate)$/,
  },
  { method: "POST", pattern: /^tasks\/[\w-]+\/plan(\/clear)?$/ },
  { method: "GET", pattern: /^audit$/ },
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
  // The audit trail takes only a bounded limit, checked here like the other contexts (FR-CMN-04.6).
  if (joined === "audit") {
    const audit = auditTarget(request, "dfi");
    if (audit === null) return badLimit();
    return proxyDfi(request, audit, { method: "GET" });
  }
  const target = `/api/v1/dfi/${path.map(encodeURIComponent).join("/")}${new URL(request.url).search}`;
  const hasBody = request.method !== "GET";
  return proxyDfi(request, target, {
    method: request.method,
    ...(hasBody
      ? {
          body: await request.text(),
          headers: { "Content-Type": "application/json" },
        }
      : {}),
  });
}

export const GET = forward;
export const POST = forward;
