import { proxyTste } from "../../../../../../lib/server/tste-proxy";

export const dynamic = "force-dynamic";

export async function POST(
  request: Request,
  context: { params: Promise<{ decisionId: string }> },
) {
  const { decisionId } = await context.params;
  return proxyTste(
    request,
    `/api/v1/tste/decisions/${encodeURIComponent(decisionId)}/confirmations`,
    {
      body: await request.text(),
      headers: { "Content-Type": "application/json" },
      method: "POST",
    },
  );
}
