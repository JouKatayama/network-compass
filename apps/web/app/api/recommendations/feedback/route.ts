import { proxyWrite } from "../../../../lib/server/api-proxy";

export const dynamic = "force-dynamic";

export function POST(request: Request) {
  return proxyWrite(request, "/api/v1/me/recommendations/feedback");
}
