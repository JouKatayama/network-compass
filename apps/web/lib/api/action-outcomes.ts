export interface ActionOutcomes {
  contactedCount: number;
  deepenedCount: number;
  windowDays: number;
  deepenedRatio: number;
}

export class ActionOutcomesRequestError extends Error {
  constructor() {
    super("Action outcomes request failed");
    this.name = "ActionOutcomesRequestError";
  }
}

export async function fetchActionOutcomes(
  signal?: AbortSignal,
): Promise<ActionOutcomes> {
  let response: Response;
  try {
    response = await fetch("/api/action-outcomes", {
      headers: { Accept: "application/json" },
      signal,
    });
  } catch {
    throw new ActionOutcomesRequestError();
  }

  if (!response.ok) throw new ActionOutcomesRequestError();
  return (await response.json()) as ActionOutcomes;
}
