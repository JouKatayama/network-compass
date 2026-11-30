import type {
  InsightActionSchema,
  InsightSchema,
  InsightsResponseSchema,
} from "./generated/types.gen";

export type { InsightActionSchema, InsightSchema, InsightsResponseSchema };

export async function fetchInsights(
  signal?: AbortSignal,
): Promise<InsightsResponseSchema> {
  const res = await fetch("/api/insights", {
    headers: { Accept: "application/json" },
    signal,
  });
  if (!res.ok) throw new Error("Failed to fetch insights");
  return (await res.json()) as InsightsResponseSchema;
}

/** Only these two places are ever linked to. Anything else the server sends is not followed. */
export function insightHref(action: InsightActionSchema): string | null {
  if (action.kind === "PEOPLE_SEARCH" && action.organizationId) {
    return `/people?organizationId=${encodeURIComponent(action.organizationId)}`;
  }
  if (action.kind === "SETTINGS_SKILLS") return "/settings#skills-heading";
  return null;
}
