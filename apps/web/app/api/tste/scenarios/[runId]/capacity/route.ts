import { proxyTste } from "../../../../../../lib/server/tste-proxy";

export const dynamic = "force-dynamic";

// UI-29: read-only. Weekly totals and per-role hours for one scenario; nothing per person.
export async function GET(
  request: Request,
  context: { params: Promise<{ runId: string }> },
) {
  const { runId } = await context.params;
  return proxyTste(
    request,
    `/api/v1/tste/scenarios/${encodeURIComponent(runId)}/capacity${new URL(request.url).search}`,
  );
}
