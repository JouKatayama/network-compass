import { proxyTste } from "../../../../../../../lib/server/tste-proxy";

export const dynamic = "force-dynamic";

export async function GET(
  request: Request,
  context: { params: Promise<{ runId: string }> },
) {
  const { runId } = await context.params;
  return proxyTste(
    request,
    `/api/v1/tste/scenarios/${encodeURIComponent(runId)}/capability-graph/complements${new URL(request.url).search}`,
  );
}
