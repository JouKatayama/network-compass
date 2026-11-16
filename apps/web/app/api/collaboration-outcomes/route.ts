import { proxyNetworkCompassApi } from "../../../lib/server/api-proxy";

export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const body = await request.text();
  return proxyNetworkCompassApi("/api/v1/me/collaboration-outcomes", {
    method: "POST",
    body,
    headers: { "Content-Type": "application/json" },
  });
}
