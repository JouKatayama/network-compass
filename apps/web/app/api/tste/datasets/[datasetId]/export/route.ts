import { NextResponse } from "next/server";

import {
  identityHeaders,
  refusedInProduction,
} from "../../../../../../lib/server/identity-forward";

export const dynamic = "force-dynamic";

const DEFAULT_API_URL = "http://127.0.0.1:8000";
const FORMATS = new Set(["json", "roles_csv", "evidence_csv"]);

// Passes the file through untouched so the browser downloads it with the API's filename.
// Like every other TSTE relay, it refuses in production when no verified identity is set up
// (ADR-016): demo headers are never forwarded there.
export async function GET(
  request: Request,
  context: { params: Promise<{ datasetId: string }> },
) {
  const identity = identityHeaders(request, "tste");
  if (identity === null) return refusedInProduction();
  const { datasetId } = await context.params;
  const format = new URL(request.url).searchParams.get("format") ?? "json";
  if (!FORMATS.has(format)) {
    return NextResponse.json(
      { error: { code: "TSTE_EXPORT_FORMAT_INVALID" } },
      { status: 400 },
    );
  }
  const apiUrl = (
    process.env.NETWORK_COMPASS_API_INTERNAL_URL ?? DEFAULT_API_URL
  ).replace(/\/$/, "");
  try {
    const response = await fetch(
      `${apiUrl}/api/v1/tste/datasets/${encodeURIComponent(datasetId)}/export?format=${format}`,
      { cache: "no-store", headers: identity },
    );
    const headers = new Headers();
    for (const name of ["content-type", "content-disposition"]) {
      const value = response.headers.get(name);
      if (value) headers.set(name, value);
    }
    return new NextResponse(await response.text(), {
      headers,
      status: response.status,
    });
  } catch {
    return NextResponse.json(
      { error: { code: "NETWORK_UNAVAILABLE" } },
      { status: 502 },
    );
  }
}
