import { NextResponse } from "next/server";

import { proxyTste } from "../../../../lib/server/tste-proxy";

export const dynamic = "force-dynamic";

// ADR-024: review cycles. Closed here too unless this deployment turned the switch on, so the
// web side never relays them on its own; the API has a switch of the same name.
const reviewCyclesOn = () =>
  ["1", "true", "yes", "on"].includes(
    (process.env.NETWORK_COMPASS_TSTE_REVIEW_CYCLES ?? "").trim().toLowerCase(),
  );

// Only the person-facing endpoints are reachable through this generic proxy, each with the one
// method the API serves it with (FR-CMN-04.2). Anything else is 404 without asking the API.
const ALLOWED: { method: string; pattern: RegExp; reviewCycles?: true }[] = [
  {
    method: "GET",
    pattern: /^me\/(profile|activity|decisions|support-requests)$/,
  },
  { method: "PUT", pattern: /^me\/preferences$/ },
  { method: "POST", pattern: /^me\/preferences\/revoke$/ },
  { method: "POST", pattern: /^me\/support-offers$/ },
  { method: "PUT", pattern: /^me\/support-offers\/[\w-]+$/ },
  { method: "POST", pattern: /^me\/support-offers\/[\w-]+\/revoke$/ },
  {
    method: "POST",
    pattern: /^me\/support-requests\/[\w-]+\/(answer|revoke)$/,
  },
  { method: "GET", pattern: /^scenarios\/[\w-]+\/support-requests$/ },
  { method: "POST", pattern: /^scenarios\/[\w-]+\/support-requests$/ },
  {
    method: "POST",
    pattern: /^scenarios\/[\w-]+\/support-requests\/[\w-]+\/withdraw$/,
  },
  { method: "PUT", pattern: /^datasets\/[\w-]+\/roles\/[\w-]+$/ },
  {
    method: "GET",
    pattern: /^datasets\/[\w-]+\/review-cycles\/[\w-]+$/,
    reviewCycles: true,
  },
  {
    method: "POST",
    pattern: /^datasets\/[\w-]+\/review-cycles$/,
    reviewCycles: true,
  },
];

async function forward(
  request: Request,
  context: { params: Promise<{ path: string[] }> },
) {
  const { path } = await context.params;
  const joined = path.join("/");
  const allowed = ALLOWED.find(
    (a) => a.method === request.method && a.pattern.test(joined),
  );
  if (!allowed || (allowed.reviewCycles && !reviewCyclesOn())) {
    return NextResponse.json({ error: { code: "NOT_FOUND" } }, { status: 404 });
  }
  const target = `/api/v1/tste/${path.map(encodeURIComponent).join("/")}${new URL(request.url).search}`;
  const hasBody = request.method !== "GET";
  // A retry key, if the caller sent one, goes along so a retried write is done once (ADR-024).
  const retryKey = request.headers.get("Idempotency-Key");
  return proxyTste(request, target, {
    method: request.method,
    ...(hasBody
      ? {
          body: await request.text(),
          headers: {
            "Content-Type": "application/json",
            ...(retryKey ? { "Idempotency-Key": retryKey.slice(0, 80) } : {}),
          },
        }
      : {}),
  });
}

export const GET = forward;
export const POST = forward;
export const PUT = forward;
