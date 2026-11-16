export type NetworkRampPhase =
  "BELONG" | "LEARN_CONNECT" | "EXPAND" | "ACTIVATE" | "LAND_CONNECT";

export interface RampPerson {
  personId: string;
  displayName: string;
  role?: string | null;
  avatarUrl?: string | null;
}

export interface RampRecommendation {
  person: RampPerson;
  type: "RAMP";
  reasonCodes: string[];
  score: number;
}

export interface NetworkRampResponse {
  eligible: boolean;
  phase: NetworkRampPhase | null;
  phaseLabel: string | null;
  recommendations: RampRecommendation[];
  insight: string | null;
}

export class NetworkRampRequestError extends Error {
  constructor() {
    super("Network ramp request failed");
    this.name = "NetworkRampRequestError";
  }
}

export async function fetchNetworkRamp(
  signal?: AbortSignal,
): Promise<NetworkRampResponse> {
  let response: Response;
  try {
    response = await fetch("/api/network-ramp", {
      headers: { Accept: "application/json" },
      signal,
    });
  } catch {
    throw new NetworkRampRequestError();
  }

  if (!response.ok) throw new NetworkRampRequestError();
  return (await response.json()) as NetworkRampResponse;
}
