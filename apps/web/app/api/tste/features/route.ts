import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

// Read on the server so the screen never shows a feature this deployment has not turned on.
// The API has its own switch; both are set together (see docs/architecture/adr/ADR-015).
export function GET() {
  const value = (process.env.NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH ?? "")
    .trim()
    .toLowerCase();
  return NextResponse.json({
    capabilityGraph: ["1", "true", "yes", "on"].includes(value),
  });
}
