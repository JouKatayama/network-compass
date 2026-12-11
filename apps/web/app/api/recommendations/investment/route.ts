import { proxyNetworkCompassApi } from "../../../../lib/server/api-proxy";

export const dynamic = "force-dynamic";

/** Only a whole number from 1 to 6, and a skill name of 1 to 100 characters, are passed on. */
export async function GET(request: Request) {
  const params = new URL(request.url).searchParams;
  const limit = params.get("limit");
  const skill = params.get("skill");
  const query = new URLSearchParams({ type: "investment" });
  if (limit !== null && /^[1-6]$/.test(limit)) query.set("limit", limit);
  if (
    skill !== null &&
    skill.length >= 1 &&
    skill.length <= 100 &&
    !/[\u0000-\u001f\u007f]/.test(skill)
  )
    query.set("skill", skill);
  return proxyNetworkCompassApi(`/api/v1/me/recommendations?${query}`);
}
