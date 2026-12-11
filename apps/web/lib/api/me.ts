import type { NetworkGapResponseSchema } from "./generated/types.gen";

export type { NetworkGapResponseSchema };

export interface MeSchema {
  personId: string;
  displayName: string;
  role: string | null;
  organization: { id: string; name: string } | null;
  location: string | null;
  avatarUrl: string | null;
}

export async function fetchMe(signal?: AbortSignal): Promise<MeSchema> {
  const res = await fetch("/api/people/me", {
    headers: { Accept: "application/json" },
    signal,
  });
  if (!res.ok) throw new Error("Failed to fetch current user");
  return (await res.json()) as MeSchema;
}

export async function fetchNetworkGaps(
  signal?: AbortSignal,
): Promise<NetworkGapResponseSchema> {
  const res = await fetch("/api/network-gaps", {
    headers: { Accept: "application/json" },
    signal,
  });
  if (!res.ok) throw new Error("Failed to fetch network gaps");
  return (await res.json()) as NetworkGapResponseSchema;
}
