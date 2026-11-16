import { proxyTste } from "../../../../../../lib/server/tste-proxy";

export const dynamic = "force-dynamic";

export async function GET(
  request: Request,
  context: { params: Promise<{ datasetId: string }> },
) {
  const { datasetId } = await context.params;
  return proxyTste(
    request,
    `/api/v1/tste/datasets/${encodeURIComponent(datasetId)}/overview`,
  );
}
