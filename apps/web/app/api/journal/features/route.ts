import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

// Read on the server so the screen never shows a feature this deployment has not turned on.
// The API has its own switch; both are set together (docs/architecture/adr/ADR-021).
const on = (name: string) =>
  ["1", "true", "yes", "on"].includes(
    (process.env[name] ?? "").trim().toLowerCase(),
  );

export function GET() {
  return NextResponse.json({ journal: on("NETWORK_COMPASS_JOURNAL") });
}
