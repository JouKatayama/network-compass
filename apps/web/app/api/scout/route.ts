import { type NextRequest } from "next/server";

import { proxyNetworkCompassApi } from "../../../lib/server/api-proxy";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  const skillId = request.nextUrl.searchParams.get("skillId") ?? "";
  return proxyNetworkCompassApi(
    `/api/v1/scout/search?skillId=${encodeURIComponent(skillId)}`,
  );
}
