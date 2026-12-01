import { proxyNetworkCompassApi } from "../../../../lib/server/api-proxy";

export const dynamic = "force-dynamic";

export async function GET() {
  return proxyNetworkCompassApi("/api/v1/me/profile-view-sharing");
}

export async function PUT(request: Request) {
  const body = await request.text();
  return proxyNetworkCompassApi("/api/v1/me/profile-view-sharing", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body,
  });
}
