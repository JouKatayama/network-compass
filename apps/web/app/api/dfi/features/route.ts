import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

// Read on the server so the screen never shows a feature this deployment has not turned on.
// The API has its own switch; both are set together (docs/architecture/adr/ADR-018).
const on = (name: string) =>
  ["1", "true", "yes", "on"].includes(
    (process.env[name] ?? "").trim().toLowerCase(),
  );

export function GET() {
  const dfi = on("NETWORK_COMPASS_DFI");
  // The analysis has its own switch and is meaningless without the flow itself.
  return NextResponse.json({
    analytics: dfi && on("NETWORK_COMPASS_DFI_ANALYTICS"),
    dfi,
  });
}
