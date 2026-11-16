export type BusinessNetworkingTier = "direct" | "intro" | "nurture";

export interface BusinessNetworkingPerson {
  personId: string;
  displayName: string;
  role: string | null;
  organizationName: string | null;
  avatarUrl: string | null;
  skillNames: string[];
  tier: BusinessNetworkingTier;
  reasonText: string;
}

export interface BusinessNetworkingCandidates {
  skillName: string;
  direct: BusinessNetworkingPerson[];
  intro: BusinessNetworkingPerson[];
  nurture: BusinessNetworkingPerson[];
}

export class BusinessNetworkingRequestError extends Error {
  constructor() {
    super("Business networking request failed");
    this.name = "BusinessNetworkingRequestError";
  }
}

export async function fetchBusinessNetworkingCandidates(
  skillId: string,
  signal?: AbortSignal,
): Promise<BusinessNetworkingCandidates> {
  let response: Response;
  try {
    response = await fetch(
      `/api/business-networking?skillId=${encodeURIComponent(skillId)}`,
      { headers: { Accept: "application/json" }, signal },
    );
  } catch {
    throw new BusinessNetworkingRequestError();
  }

  if (!response.ok) throw new BusinessNetworkingRequestError();
  return (await response.json()) as BusinessNetworkingCandidates;
}
