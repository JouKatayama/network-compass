export interface SkillSchema {
  skillId: string;
  name: string;
}

export interface SkillsResponseSchema {
  skills: SkillSchema[];
}

export interface LocationsResponseSchema {
  locations: string[];
}

export async function fetchLocations(
  signal?: AbortSignal,
): Promise<LocationsResponseSchema> {
  const res = await fetch("/api/locations", {
    headers: { Accept: "application/json" },
    signal,
  });
  if (!res.ok) throw new Error("Failed to fetch locations");
  return (await res.json()) as LocationsResponseSchema;
}

export async function fetchSkills(
  signal?: AbortSignal,
): Promise<SkillsResponseSchema> {
  const res = await fetch("/api/skills", {
    headers: { Accept: "application/json" },
    signal,
  });
  if (!res.ok) throw new Error("Failed to fetch skills");
  return (await res.json()) as SkillsResponseSchema;
}

export interface CollaborationOutcomeRequest {
  eventType: "TEAM_SUGGESTION_ACCEPTED" | "CONTACT_INITIATED";
  teamMemberIds: string[];
  contextSkillIds: string[];
  preferredLocation?: string | null;
  teamId?: string | null;
}

export interface CollaborationOutcomeResponse {
  eventId: string;
  recordedAt: string;
}

export async function recordCollaborationOutcome(
  request: CollaborationOutcomeRequest,
  signal?: AbortSignal,
): Promise<CollaborationOutcomeResponse> {
  const res = await fetch("/api/collaboration-outcomes", {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify(request),
    signal,
  });
  if (!res.ok) throw new Error("Failed to record collaboration outcome");
  return (await res.json()) as CollaborationOutcomeResponse;
}
