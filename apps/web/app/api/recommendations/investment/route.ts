import { proxyNetworkCompassApi } from "../../../../lib/server/api-proxy";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  const raw = new URL(request.url).searchParams.get("limit");
  const limit = raw !== null && /^[1-6]$/.test(raw) ? `&limit=${raw}` : "";
  return proxyNetworkCompassApi(
    `/api/v1/me/recommendations?type=investment${limit}`,
  );
}
