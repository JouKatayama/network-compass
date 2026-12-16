import { auditTarget, badLimit } from "../../../../lib/server/audit-route";
import { proxyJournal } from "../../../../lib/server/journal-proxy";

export const dynamic = "force-dynamic";

// The trail of who did which kind of thing, codes only (UI-35). Administrators only: the API
// refuses every other role. Nothing a person wrote is in it.
export async function GET(request: Request) {
  const target = auditTarget(request, "journal");
  if (target === null) return badLimit();
  return proxyJournal(request, target);
}
