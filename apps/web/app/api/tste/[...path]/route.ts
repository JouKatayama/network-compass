import { NextResponse } from "next/server";

import { proxyTste } from "../../../../lib/server/tste-proxy";

export const dynamic = "force-dynamic";

// Only the person-facing endpoints are reachable through this generic proxy.
const ALLOWED = [
  /^me\/(profile|activity|decisions|support-requests|preferences|preferences\/revoke)$/,
  /^me\/support-offers(\/[\w-]+(\/revoke)?)?$/,
  /^me\/support-requests\/[\w-]+\/answer$/,
  /^scenarios\/[\w-]+\/support-requests$/,
  /^scenarios\/[\w-]+\/support-requests\/[\w-]+\/withdraw$/,
  /^datasets\/[\w-]+\/roles\/[\w-]+$/,
];

async function forward(
  request: Request,
  context: { params: Promise<{ path: string[] }> },
) {
  const { path } = await context.params;
  const joined = path.join("/");
  if (!ALLOWED.some((pattern) => pattern.test(joined))) {
    return NextResponse.json({ error: { code: "NOT_FOUND" } }, { status: 404 });
  }
  const target = `/api/v1/tste/${path.map(encodeURIComponent).join("/")}${new URL(request.url).search}`;
  const hasBody = request.method !== "GET";
  return proxyTste(request, target, {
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
export const PUT = forward;
