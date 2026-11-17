import { proxyTste } from "../../../../../lib/server/tste-proxy";

export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  return proxyTste(
    request,
    `/api/v1/tste/capability-graph/diff${new URL(request.url).search}`,
  );
}
