import {
  proxyNetworkCompassApi,
  proxyWrite,
} from "../../../../lib/server/api-proxy";

export const dynamic = "force-dynamic";

export async function GET() {
  return proxyNetworkCompassApi("/api/v1/me/profile-view-sharing");
}

export function PUT(request: Request) {
  return proxyWrite(request, "/api/v1/me/profile-view-sharing");
}
