export type NetworkUpdateType =
  "INTERACTION_RECORDED" | "RELATIONSHIP_RECONNECTED" | "RELATIONSHIP_DORMANT";

export interface NetworkUpdatePerson {
  personId: string;
  displayName: string;
  role?: string | null;
  avatarUrl?: string | null;
}

export interface NetworkUpdateItem {
  type: NetworkUpdateType;
  person: NetworkUpdatePerson;
  occurredAt: string;
  label: string;
}

export interface NetworkInsight {
  text: string;
  activeCount: number;
  dormantCount: number;
}

export interface HomeFeedResponse {
  networkUpdates: NetworkUpdateItem[];
  insight: NetworkInsight;
}

export class HomeFeedRequestError extends Error {
  constructor() {
    super("Home feed request failed");
    this.name = "HomeFeedRequestError";
  }
}

export async function fetchHomeFeed(
  signal?: AbortSignal,
): Promise<HomeFeedResponse> {
  let response: Response;
  try {
    response = await fetch("/api/home-feed", {
      headers: { Accept: "application/json" },
      signal,
    });
  } catch {
    throw new HomeFeedRequestError();
  }

  if (!response.ok) throw new HomeFeedRequestError();
  return (await response.json()) as HomeFeedResponse;
}
