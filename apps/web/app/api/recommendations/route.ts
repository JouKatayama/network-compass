import { proxyNetworkCompassApi } from "../../../lib/server/api-proxy";

export const dynamic = "force-dynamic";

/** Only a whole number from 1 to 6 is passed on; anything else leaves the API's default. */
function limitQuery(request: Request): string {
  const raw = new URL(request.url).searchParams.get("limit");
  return raw !== null && /^[1-6]$/.test(raw) ? `limit=${raw}` : "";
}

export async function GET(request: Request) {
  const query = limitQuery(request);
  return proxyNetworkCompassApi(
    `/api/v1/me/recommendations${query ? `?${query}` : ""}`,
  );
}
