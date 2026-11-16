export interface ScoutSkill {
  skillId: string;
  name: string;
}

export interface ScoutPerson {
  person: {
    personId: string;
    displayName: string;
    role: string | null;
    organization: { id: string; name: string } | null;
    location: string | null;
    avatarUrl: string | null;
  };
  publicSkills: ScoutSkill[];
}

export interface ScoutSearchResponse {
  items: ScoutPerson[];
  skillName: string | null;
}

class ScoutError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ScoutError";
  }
}

export async function fetchScoutResults(
  skillId: string,
  signal?: AbortSignal,
): Promise<ScoutSearchResponse> {
  const res = await fetch(`/api/scout?skillId=${encodeURIComponent(skillId)}`, {
    headers: { Accept: "application/json" },
    signal,
  });
  if (!res.ok) throw new ScoutError("Failed to fetch scout results");
  return (await res.json()) as ScoutSearchResponse;
}
