export interface NetworkHealth {
  totalConnections: number;
  activeCount: number;
  closeCount: number;
  dormantCount: number;
  weakTieCount: number;
  activeRatio: number;
  reconnectDueCount: number;
  renewalCount: number;
  avgRelationshipStrength: number;
  avgReciprocity: number;
  avgChannelDiversity: number;
}

export class NetworkHealthRequestError extends Error {
  constructor() {
    super("Network health request failed");
    this.name = "NetworkHealthRequestError";
  }
}

export async function fetchNetworkHealth(
  signal?: AbortSignal,
): Promise<NetworkHealth> {
  let response: Response;
  try {
    response = await fetch("/api/network-health", {
      headers: { Accept: "application/json" },
      signal,
    });
  } catch {
    throw new NetworkHealthRequestError();
  }

  if (!response.ok) throw new NetworkHealthRequestError();
  return (await response.json()) as NetworkHealth;
}
