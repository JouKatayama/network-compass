"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState, useSyncExternalStore } from "react";

import {
  fetchTsteDatasets,
  fetchTsteOverview,
  downloadTsteExport,
  getTsteRole,
  saveRoleCard,
  subscribeTsteIdentity,
  tsteErrorText,
  type ExportFormat,
  type RoleRequirement,
  type TsteRole,
} from "../../lib/api/tste";
import { AppRail } from "../shared/app-rail";
import { EVIDENCE_LEVEL_LABEL, formatPeriod } from "./labels";
import { RequirementMapSection } from "./requirement-map-panel";
import { RoleEditor } from "./role-editor";
import { TsteNav, useCanUse } from "./tste-nav";

const EXPORTS: { format: ExportFormat; label: string }[] = [
  { format: "json", label: "JSON（案件・Role・人材）" },
  { format: "roles_csv", label: "Role 条件 CSV" },
  { format: "evidence_csv", label: "Evidence CSV" },
];

function RoleRow({
  role,
  onEdit,
}: {
  role: RoleRequirement;
  onEdit: (() => void) | null;
}) {
  return (
    <tr>
      <th scope="row">
        <span className="tste-role-title">{role.title}</span>
        <span className="tste-muted">{role.objective}</span>
        {onEdit ? (
          <button
            aria-label={`${role.title} を編集`}
            onClick={onEdit}
            type="button"
          >
            編集
          </button>
        ) : null}
      </th>
      <td data-label="期間">{formatPeriod(role.period)}</td>
      <td data-label="稼働">
        {role.capacityHoursPerWeek}h/週
        {role.requiredReviewTouchpointsPerWeek > 0
          ? `・レビュー接点 週${role.requiredReviewTouchpointsPerWeek}回`
          : ""}
      </td>
      <td data-label="必要スキルと確認水準">
        <ul className="tste-skill-list">
          {role.requiredSkills.map((skill) => (
            <li key={skill.skillId}>
              <code>{skill.skillId}</code>
              <span className="tste-muted">
                {EVIDENCE_LEVEL_LABEL[skill.minEvidenceLevel]} 以上
                {skill.mustVerify ? "・検証必須" : ""}
                {skill.severity === "soft" ? "・参考" : "・必須条件"}
              </span>
            </li>
          ))}
        </ul>
      </td>
      <td data-label="絶対条件">
        {role.hardRules.length === 0 ? (
          <span className="tste-muted">—</span>
        ) : (
          <ul className="tste-plain-list">
            {role.hardRules.map((rule) => (
              <li key={rule.description}>
                {rule.description}
                {rule.requiresApproval ? (
                  <span className="tste-tag tste-tag--approval">
                    承認が必要
                  </span>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </td>
      <td data-label="区分">
        <span
          className={`tste-tag ${role.isCritical ? "tste-tag--tradeoff" : "tste-tag--pending"}`}
        >
          {role.isCritical ? "必須 Role" : "任意 Role"}
        </span>
        {role.allowsStretch ? (
          <span className="tste-tag tste-tag--tradeoff">Stretch 可</span>
        ) : null}
      </td>
    </tr>
  );
}

export function ProjectStudio() {
  const [datasetChoice, setDatasetChoice] = useState<string | null>(null);
  const [downloadError, setDownloadError] = useState<unknown>(null);
  const [editing, setEditing] = useState<string | null>(null);
  const queryClient = useQueryClient();
  const role = useSyncExternalStore(
    subscribeTsteIdentity,
    getTsteRole,
    () => "pl" as TsteRole,
  );
  const canEdit = role === "pl" || role === "staffing";
  const datasets = useQuery({
    queryFn: ({ signal }) => fetchTsteDatasets(signal),
    queryKey: ["tste-datasets"],
  });
  const datasetId = datasetChoice ?? datasets.data?.[0]?.datasetId ?? null;
  const allowed = useCanUse("projects");
  const overview = useQuery({
    enabled: allowed && datasetId !== null,
    queryFn: ({ signal }) => fetchTsteOverview(datasetId ?? "", signal),
    queryKey: ["tste-overview", datasetId],
  });
  const data = overview.data;
  const save = useMutation({
    mutationFn: (input: {
      roleId: string;
      form: Parameters<typeof saveRoleCard>[2];
    }) => saveRoleCard(datasetId ?? "", input.roleId, input.form),
    onSuccess: (next) => {
      queryClient.setQueryData(["tste-overview", datasetId], next);
      setEditing(null);
    },
  });
  const skillOptions = [
    ...new Set(
      (data?.roles ?? []).flatMap((r) =>
        r.requiredSkills.map((s) => s.skillId),
      ),
    ),
  ].sort();

  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">
              TEAM DESIGN · 02 PROJECT &amp; ROLE STUDIO
            </p>
            <h1>案件と Role の条件</h1>
            <TsteNav current="projects" />
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag tste-tag--shadow">Shadow Mode</span>
            <span className="tste-tag tste-tag--pending">架空データ</span>
          </div>
        </header>

        <section aria-label="データセット" className="tste-card tste-context">
          <label className="tste-field">
            <span>データセット</span>
            <select
              onChange={(e) => setDatasetChoice(e.target.value)}
              value={datasetId ?? ""}
            >
              {(datasets.data ?? []).map((d) => (
                <option key={d.datasetId} value={d.datasetId}>
                  {d.name}
                </option>
              ))}
            </select>
          </label>
          {datasetId ? (
            <div className="tste-export" role="group" aria-label="書き出し">
              {EXPORTS.map(({ format, label }) => (
                <button
                  className="tste-link-button"
                  key={format}
                  onClick={() => {
                    setDownloadError(null);
                    downloadTsteExport(datasetId, format).catch(
                      setDownloadError,
                    );
                  }}
                  type="button"
                >
                  {label}
                </button>
              ))}
            </div>
          ) : null}
          <p className="tste-muted tste-note">
            書き出しには、本人が公開した希望（Will / Career /
            Stretch）は含まれません。 Role 条件は、PL / Staffing
            が編集できます（新しい Role の追加と取り込みは未対応です）。
          </p>
        </section>

        {overview.isError || datasets.isError || downloadError ? (
          <p className="tste-error" role="alert">
            {tsteErrorText(
              overview.error ?? datasets.error ?? downloadError,
              "読み込みに失敗しました。時間をおいて再度お試しください。",
            )}
          </p>
        ) : null}
        {overview.isLoading ? (
          <p className="tste-muted" role="status">
            読み込み中…
          </p>
        ) : null}

        {data
          ? data.projects.map((project) => {
              const roles = data.roles.filter(
                (r) => r.projectId === project.projectId,
              );
              return (
                <section
                  aria-labelledby={`tste-project-${project.projectId}`}
                  className="tste-card"
                  key={project.projectId}
                >
                  <h2 id={`tste-project-${project.projectId}`}>
                    {project.name}
                  </h2>
                  <p className="tste-muted">
                    {formatPeriod(project.period)}
                    {project.workLocations.length > 0
                      ? `・拠点: ${project.workLocations.join("・")}`
                      : ""}
                  </p>
                  <p>{project.outcome}</p>
                  <div className="tste-table-wrap">
                    <table className="tste-table tste-table--stack">
                      <caption className="sr-only">
                        {project.name} の Role 条件
                      </caption>
                      <thead>
                        <tr>
                          <th scope="col">Role</th>
                          <th scope="col">期間</th>
                          <th scope="col">稼働</th>
                          <th scope="col">必要スキルと確認水準</th>
                          <th scope="col">絶対条件</th>
                          <th scope="col">区分</th>
                        </tr>
                      </thead>
                      <tbody>
                        {roles.map((role) => (
                          <RoleRow
                            key={role.roleId}
                            onEdit={
                              canEdit
                                ? () => {
                                    save.reset();
                                    setEditing(role.roleId);
                                  }
                                : null
                            }
                            role={role}
                          />
                        ))}
                      </tbody>
                    </table>
                  </div>
                  {roles
                    .filter((r) => r.roleId === editing)
                    .map((r) => (
                      <RoleEditor
                        busy={save.isPending}
                        error={
                          save.isError
                            ? tsteErrorText(
                                save.error,
                                "保存できませんでした。",
                              )
                            : null
                        }
                        key={r.roleId}
                        onCancel={() => setEditing(null)}
                        onSave={(form) =>
                          save.mutate({ form, roleId: r.roleId })
                        }
                        role={r}
                        skillOptions={skillOptions}
                      />
                    ))}
                </section>
              );
            })
          : null}

        {data ? <RequirementMapSection overview={data} /> : null}

        {data && data.tasks.length > 0 ? (
          <section aria-labelledby="tste-task-heading" className="tste-card">
            <h2 id="tste-task-heading">タスクの依存関係</h2>
            <ul className="tste-plain-list">
              {data.tasks.map((task) => {
                const role = data.roles.find((r) => r.roleId === task.roleId);
                const reviewer = data.roles.find(
                  (r) => r.roleId === task.reviewerRoleId,
                );
                const dependencies = task.dependencyIds
                  .map(
                    (id) =>
                      data.tasks.find((t) => t.taskId === id)?.title ?? id,
                  )
                  .join("、");
                return (
                  <li key={task.taskId}>
                    <strong>{task.title}</strong>
                    <span className="tste-muted">
                      （{role?.title ?? task.roleId}
                      {dependencies ? `・先行: ${dependencies}` : ""}
                      {reviewer ? `・レビュー: ${reviewer.title}` : ""}）
                    </span>
                  </li>
                );
              })}
            </ul>
          </section>
        ) : null}

        <p className="tste-muted tste-note">
          <Link href="/tste/scenarios">チーム設計シナリオへ</Link>
        </p>
      </main>
    </div>
  );
}
