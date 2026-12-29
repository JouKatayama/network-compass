import { auditTarget, badLimit } from "../../../../lib/server/audit-route";
import { proxyTste } from "../../../../lib/server/tste-proxy";

export const dynamic = "force-dynamic";

// Only a bounded limit goes through, checked here before the API is asked (FR-CMN-04.6).
export async function GET(request: Request) {
  const target = auditTarget(request, "tste");
  if (target === null) return badLimit();
  return proxyTste(request, target);
}
