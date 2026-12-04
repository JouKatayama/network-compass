import type {
  RecommendationFeedbackRequestSchema,
  RecommendationFeedbackResponseSchema,
  RecommendationsResponseSchema,
} from "./generated";

export class RecommendationsRequestError extends Error {
  constructor() {
    super("Recommendations request failed");
    this.name = "RecommendationsRequestError";
  }
}

const withLimit = (path: string, limit?: number) =>
  limit === undefined ? path : `${path}?limit=${limit}`;

export async function fetchRecommendations(
  signal?: AbortSignal,
  limit?: number,
): Promise<RecommendationsResponseSchema> {
  let response: Response;
  try {
    response = await fetch(withLimit("/api/recommendations", limit), {
      headers: { Accept: "application/json" },
      signal,
    });
  } catch {
    throw new RecommendationsRequestError();
  }

  if (!response.ok) throw new RecommendationsRequestError();
  return (await response.json()) as RecommendationsResponseSchema;
}

export async function fetchInvestmentRecommendations(
  signal?: AbortSignal,
  limit?: number,
): Promise<RecommendationsResponseSchema> {
  let response: Response;
  try {
    response = await fetch(
      withLimit("/api/recommendations/investment", limit),
      {
        headers: { Accept: "application/json" },
        signal,
      },
    );
  } catch {
    throw new RecommendationsRequestError();
  }

  if (!response.ok) throw new RecommendationsRequestError();
  return (await response.json()) as RecommendationsResponseSchema;
}

export async function postRecommendationFeedback(
  body: RecommendationFeedbackRequestSchema,
): Promise<RecommendationFeedbackResponseSchema> {
  let response: Response;
  try {
    response = await fetch("/api/recommendations/feedback", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify(body),
    });
  } catch {
    throw new RecommendationsRequestError();
  }

  if (!response.ok) throw new RecommendationsRequestError();
  return (await response.json()) as RecommendationFeedbackResponseSchema;
}
