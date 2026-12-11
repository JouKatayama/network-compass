import { type NextRequest, NextResponse } from "next/server";
import { proxyNetworkCompassApi } from "../../../lib/server/api-proxy";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  const skillId = request.nextUrl.searchParams.get("skillId");
  if (!skillId) {
    return NextResponse.json(
      { detail: "skillId is required" },
      { status: 422 },
    );
  }
  return proxyNetworkCompassApi(
    `/api/v1/me/business-networking-candidates?skill_id=${encodeURIComponent(skillId)}`,
  );
}
