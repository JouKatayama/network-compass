import type {
  EvidenceLevel,
  HardRule,
  ProjectOverview,
  Severity,
} from "../../lib/api/tste";

export interface RequiredSkillView {
  skillId: string;
  minEvidenceLevel: EvidenceLevel;
  mustVerify: boolean;
  severity: Severity;
}

export interface TaskView {
  taskId: string;
  title: string;
  dependencies: string[];
  reviewerRoleTitle: string | null;
}

export interface RoleRequirementView {
  roleId: string;
  title: string;
  objective: string;
  isCritical: boolean;
  allowsStretch: boolean;
  reviewTouchpointsPerWeek: number;
  skills: RequiredSkillView[];
  hardRules: HardRule[];
  tasks: TaskView[];
}

export interface ProjectRequirementView {
  projectId: string;
  name: string;
  roles: RoleRequirementView[];
}

export interface SharedSkillView {
  skillId: string;
  needs: {
    roleId: string;
    roleTitle: string;
    minEvidenceLevel: EvidenceLevel;
    severity: Severity;
  }[];
}

export interface RequirementMap {
  projects: ProjectRequirementView[];
  sharedSkills: SharedSkillView[];
}

/**
 * What each project asks for, as it is written in the Role cards. It reads the overview only:
 * no person, evidence, scenario or score takes part, so nothing here says who can meet a need.
 */
export function buildRequirementMap(overview: ProjectOverview): RequirementMap {
  const titleOf = new Map(overview.roles.map((r) => [r.roleId, r.title]));
  const taskTitle = new Map(overview.tasks.map((t) => [t.taskId, t.title]));

  const projects = overview.projects.map((project) => ({
    name: project.name,
    projectId: project.projectId,
    roles: overview.roles
      .filter((r) => r.projectId === project.projectId)
      .map((role) => ({
        allowsStretch: role.allowsStretch,
        hardRules: role.hardRules,
        isCritical: role.isCritical,
        objective: role.objective,
        reviewTouchpointsPerWeek: role.requiredReviewTouchpointsPerWeek,
        roleId: role.roleId,
        skills: role.requiredSkills.map((s) => ({
          minEvidenceLevel: s.minEvidenceLevel,
          mustVerify: s.mustVerify,
          severity: s.severity,
          skillId: s.skillId,
        })),
        tasks: overview.tasks
          .filter((t) => t.roleId === role.roleId)
          .map((t) => ({
            dependencies: t.dependencyIds.map((id) => taskTitle.get(id) ?? id),
            reviewerRoleTitle: t.reviewerRoleId
              ? (titleOf.get(t.reviewerRoleId) ?? t.reviewerRoleId)
              : null,
            taskId: t.taskId,
            title: t.title,
          })),
        title: role.title,
      })),
  }));

  const bySkill = new Map<string, SharedSkillView["needs"]>();
  for (const role of overview.roles) {
    for (const skill of role.requiredSkills) {
      const needs = bySkill.get(skill.skillId) ?? [];
      needs.push({
        minEvidenceLevel: skill.minEvidenceLevel,
        roleId: role.roleId,
        roleTitle: role.title,
        severity: skill.severity,
      });
      bySkill.set(skill.skillId, needs);
    }
  }
  const sharedSkills = [...bySkill.entries()]
    .filter(([, needs]) => needs.length >= 2)
    .map(([skillId, needs]) => ({ needs, skillId }))
    .sort((a, b) => a.skillId.localeCompare(b.skillId));

  return { projects, sharedSkills };
}
