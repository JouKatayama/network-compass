import { proxyTste } from "../../../../../../lib/server/tste-proxy";

export const dynamic = "force-dynamic";

export async function POST(
  request: Request,
  context: { params: Promise<{ runId: string }> },
) {
  const { runId } = await context.params;
  return proxyTste(
    request,
    `/api/v1/tste/scenarios/${encodeURIComponent(runId)}/evaluate-team`,
    {
      body: await request.text(),
      headers: { "Content-Type": "application/json" },
      method: "POST",
    },
  );
}
