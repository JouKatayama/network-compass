"use client";

import { useState } from "react";

import type { GraphNodeType, ProjectOverview } from "../../lib/api/tste";
import { NODE_LABEL } from "./capability-graph-panel";
import { EVIDENCE_LEVEL_LABEL } from "./labels";
import { buildRequirementMap } from "./requirement-map";
import { useFeatures } from "./use-features";

function Kind({ type }: { type: GraphNodeType }) {
  const { glyph, label } = NODE_LABEL[type];
  return (
    <span className="tste-graph-kind">
      <span aria-hidden="true">{glyph}</span> {label}
    </span>
  );
}

function MapView({ overview }: { overview: ProjectOverview }) {
  const map = buildRequirementMap(overview);
  return (
    <>
      <ul
        aria-label="プロジェクトから必要スキルまでの階層"
        className="tste-graph-tree"
      >
        {map.projects.map((project) => (
          <li key={project.projectId}>
            <Kind type="project" /> <strong>{project.name}</strong>
            <ul>
              {project.roles.map((role) => (
                <li key={role.roleId}>
                  <Kind type="role" /> <strong>{role.title}</strong>
                  <span className="tste-muted">
                    {" "}
                    {role.isCritical ? "必須 Role" : "任意 Role"}
                    {role.allowsStretch ? "・Stretch 可" : ""}
                    {role.reviewTouchpointsPerWeek > 0
                      ? `・レビュー接点 週${role.reviewTouchpointsPerWeek}回`
                      : ""}
                  </span>
                  <ul>
                    {role.skills.map((skill) => (
                      <li key={skill.skillId}>
                        <Kind type="skill" /> {skill.skillId}{" "}
                        <span className="tste-muted">
                          {skill.severity === "soft" ? "参考" : "必須"}・
                          {EVIDENCE_LEVEL_LABEL[skill.minEvidenceLevel]} 以上
                          {skill.mustVerify ? "・検証必須" : ""}
                        </span>
                      </li>
                    ))}
                    {role.hardRules.map((rule) => (
                      <li key={rule.description}>
                        <span aria-hidden="true">⚑</span> 絶対条件:{" "}
                        {rule.description}
                        {rule.requiresApproval ? (
                          <span className="tste-tag tste-tag--approval">
                            承認が必要
                          </span>
                        ) : null}
                      </li>
                    ))}
                    {role.tasks.map((task) => (
                      <li key={task.taskId}>
                        <Kind type="task" /> {task.title}
                        <span className="tste-muted">
                          {task.dependencies.length > 0
                            ? `（先行: ${task.dependencies.join("、")}）`
                            : ""}
                          {task.reviewerRoleTitle
                            ? `（レビュー: ${task.reviewerRoleTitle}）`
                            : ""}
                        </span>
                      </li>
                    ))}
                  </ul>
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
      {map.sharedSkills.length > 0 ? (
        <div>
          <h4>複数の Role が必要とするスキル</h4>
          <ul
            aria-label="複数の Role が必要とするスキル"
            className="tste-plain-list"
          >
            {map.sharedSkills.map((shared) => (
              <li key={shared.skillId}>
                <Kind type="skill" /> {shared.skillId}{" "}
                <span className="tste-muted">
                  {shared.needs
                    .map(
                      (n) =>
                        `${n.roleTitle}（${EVIDENCE_LEVEL_LABEL[n.minEvidenceLevel]} 以上）`,
                    )
                    .join("、")}
                </span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </>
  );
}

/** Shown only when the Capability Graph feature is on. It needs no request of its own. */
export function RequirementMapSection({
  overview,
}: {
  overview: ProjectOverview;
}) {
  const [open, setOpen] = useState(false);
  const { capabilityGraph } = useFeatures();
  if (!capabilityGraph) return null;
  return (
    <section
      aria-labelledby="tste-requirement-map-heading"
      className="tste-card"
    >
      <h2 id="tste-requirement-map-heading">要求能力マップ（読み取り専用）</h2>
      <p className="tste-muted tste-note">
        案件・Role・スキル・作業のつながりを、Role
        条件に書かれたとおりに写したものです。人は含まれません。誰が満たせるかは、案ごとの「根拠ネットワーク」で確認します。点数や順位は扱いません。
      </p>
      <div className="tste-actions-row">
        <button
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
          type="button"
        >
          {open ? "要求能力マップを閉じる" : "要求能力マップを表示"}
        </button>
      </div>
      {open ? <MapView overview={overview} /> : null}
    </section>
  );
}
