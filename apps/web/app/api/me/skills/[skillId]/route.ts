import { proxyNetworkCompassApi } from "../../../../../lib/server/api-proxy";

export const dynamic = "force-dynamic";

export async function PATCH(
  request: Request,
  { params }: { params: Promise<{ skillId: string }> },
) {
  const { skillId } = await params;
  const body = await request.text();
  return proxyNetworkCompassApi(`/api/v1/me/skills/${skillId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body,
  });
}

export async function DELETE(
  _request: Request,
  { params }: { params: Promise<{ skillId: string }> },
) {
  const { skillId } = await params;
  return proxyNetworkCompassApi(`/api/v1/me/skills/${skillId}`, {
    method: "DELETE",
  });
}
