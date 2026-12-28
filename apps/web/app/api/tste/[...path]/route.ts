import { NextResponse } from "next/server";

import { proxyTste } from "../../../../lib/server/tste-proxy";

export const dynamic = "force-dynamic";

// ADR-024: review cycles. Closed here too unless this deployment turned the switch on, so the
// web side never relays them on its own; the API has a switch of the same name.
const REVIEW_CYCLES = /^datasets\/[\w-]+\/review-cycles(\/[\w-]+)?$/;
const reviewCyclesOn = () =>
  ["1", "true", "yes", "on"].includes(
    (process.env.NETWORK_COMPASS_TSTE_REVIEW_CYCLES ?? "").trim().toLowerCase(),
  );

// Only the person-facing endpoints are reachable through this generic proxy.
const ALLOWED = [
  /^me\/(profile|activity|decisions|support-requests|preferences|preferences\/revoke)$/,
  /^me\/support-offers(\/[\w-]+(\/revoke)?)?$/,
  /^me\/support-requests\/[\w-]+\/(answer|revoke)$/,
  /^scenarios\/[\w-]+\/support-requests$/,
  /^scenarios\/[\w-]+\/support-requests\/[\w-]+\/withdraw$/,
  /^datasets\/[\w-]+\/roles\/[\w-]+$/,
  REVIEW_CYCLES,
];

async function forward(
  request: Request,
  context: { params: Promise<{ path: string[] }> },
) {
  const { path } = await context.params;
  const joined = path.join("/");
  if (
    !ALLOWED.some((pattern) => pattern.test(joined)) ||
    (REVIEW_CYCLES.test(joined) && !reviewCyclesOn())
  ) {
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
