export interface MySkill {
  skillId: string;
  name: string;
  declaredAt: string;
  isPublic: boolean;
}

export interface MySkillsResponse {
  skills: MySkill[];
}

export interface AvailableSkill {
  skillId: string;
  name: string;
}

export interface AvailableSkillsResponse {
  skills: AvailableSkill[];
}

class MySkillsError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "MySkillsError";
  }
}

export async function fetchMySkills(
  signal?: AbortSignal,
): Promise<MySkillsResponse> {
  const res = await fetch("/api/me/skills", {
    headers: { Accept: "application/json" },
    signal,
  });
  if (!res.ok) throw new MySkillsError("Failed to fetch my skills");
  return (await res.json()) as MySkillsResponse;
}

export async function fetchAvailableSkills(
  signal?: AbortSignal,
): Promise<AvailableSkillsResponse> {
  const res = await fetch("/api/skills", {
    headers: { Accept: "application/json" },
    signal,
  });
  if (!res.ok) throw new MySkillsError("Failed to fetch available skills");
  return (await res.json()) as AvailableSkillsResponse;
}

export async function addMySkill(skillId: string): Promise<MySkill> {
  const res = await fetch("/api/me/skills", {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ skill_id: skillId }),
  });
  if (!res.ok) throw new MySkillsError("Failed to add skill");
  return (await res.json()) as MySkill;
}

export async function toggleMySkillVisibility(
  skillId: string,
  isPublic: boolean,
): Promise<MySkill> {
  const res = await fetch(`/api/me/skills/${skillId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ is_public: isPublic }),
  });
  if (!res.ok) throw new MySkillsError("Failed to toggle skill visibility");
  return (await res.json()) as MySkill;
}

export async function removeMySkill(skillId: string): Promise<void> {
  const res = await fetch(`/api/me/skills/${skillId}`, { method: "DELETE" });
  if (!res.ok && res.status !== 204)
    throw new MySkillsError("Failed to remove skill");
}
