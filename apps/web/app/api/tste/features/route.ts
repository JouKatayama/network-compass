import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

const on = (name: string) =>
  ["1", "true", "yes", "on"].includes(
    (process.env[name] ?? "").trim().toLowerCase(),
  );

// Read on the server so the screen never shows a feature this deployment has not turned on.
// The API has its own switch; both are set together (see docs/architecture/adr/ADR-015).
// v3Scenarios (S4 to S6) is only reported, for the administration screen (UI-36): the API decides
// which purposes a run makes, whatever the web side says.
export function GET() {
  return NextResponse.json({
    capabilityGraph: on("NETWORK_COMPASS_TSTE_CAPABILITY_GRAPH"),
    v3Scenarios: on("NETWORK_COMPASS_TSTE_V3_SCENARIOS"),
    // ADR-024: the review-cycle screen. The API has its own switch of the same name.
    reviewCycles: on("NETWORK_COMPASS_TSTE_REVIEW_CYCLES"),
  });
}
