import { NextResponse } from "next/server";

// One read-only audit route per context (UI-35). The API decides who may read it (administrators
// only); this only passes a bounded limit through and nothing else from the browser's URL.
export function auditTarget(request: Request, context: string): string | null {
  const raw = new URL(request.url).searchParams.get("limit") ?? "100";
  if (!/^\d{1,3}$/.test(raw)) return null;
  const limit = Number(raw);
  if (limit < 1 || limit > 200) return null;
  return `/api/v1/${context}/audit?limit=${limit}`;
}

export function badLimit(): NextResponse {
  return NextResponse.json(
    { error: { code: "INVALID_LIMIT" } },
    { status: 400 },
  );
}
