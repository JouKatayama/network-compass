import { proxyNetworkCompassApi } from "../../../../lib/server/api-proxy";

export const dynamic = "force-dynamic";

export async function GET() {
  return proxyNetworkCompassApi("/api/v1/me/skills");
}

export async function POST(request: Request) {
  const body = await request.text();
  return proxyNetworkCompassApi("/api/v1/me/skills", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body,
  });
}
