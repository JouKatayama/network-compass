import { proxyTste } from "../../../../lib/server/tste-proxy";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  const limit = new URL(request.url).searchParams.get("limit") ?? "100";
  return proxyTste(
    request,
    `/api/v1/tste/audit?limit=${encodeURIComponent(limit)}`,
  );
}
