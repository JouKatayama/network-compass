"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import {
  evaluateTsteTeam,
  tsteErrorText,
  type Scenario,
  type StoredRun,
} from "../../lib/api/tste";
import { FEASIBILITY_LABEL, STATUS_PRESENTATION, reasonNote } from "./labels";
import type { RunLookup } from "./lookup";
import { StatusBadge } from "./status-badge";

interface Draft {
  personId: string;
  isStretch: boolean;
}

function initialDraft(scenario: Scenario): Record<string, Draft> {
  return Object.fromEntries(
    scenario.proposal.assignments.map((a) => [
      a.roleId,
      { isStretch: a.isStretch, personId: a.personId },
    ]),
  );
}

/** Manual edit: every change is re-checked against all hard constraints. Nothing is saved. */
export function EditPanel({
  stored,
  scenario,
  lookup,
}: {
  stored: StoredRun;
  scenario: Scenario;
  lookup: RunLookup;
}) {
  const [draft, setDraft] = useState<Record<string, Draft>>(() =>
    initialDraft(scenario),
  );
  const [touched, setTouched] = useState(false);

  const assignments = Object.entries(draft)
    .filter(([, d]) => d.personId !== "")
    .map(([roleId, d]) => ({
      isStretch: d.isStretch,
      personId: d.personId,
      roleId,
    }));

  const check = useQuery({
    enabled: touched,
    queryFn: ({ signal }) =>
      evaluateTsteTeam(stored.runId, assignments, signal),
    queryKey: ["tste-edit", stored.runId, JSON.stringify(assignments)],
    staleTime: Infinity,
  });
  const result = check.data;
  const open =
    result?.evaluation.results.filter((r) => r.status !== "passed") ?? [];

  const change = (roleId: string, next: Partial<Draft>) => {
    setTouched(true);
    setDraft({
      ...draft,
      [roleId]: {
        ...(draft[roleId] ?? { isStretch: false, personId: "" }),
        ...next,
      },
    });
  };

  return (
    <section aria-labelledby="tste-edit-heading" className="tste-card">
      <h3 id="tste-edit-heading">手動で編集して確認する</h3>
      <p className="tste-muted tste-note">
        担当を変えるたびに、すべての必須条件を再判定します。違反のある編集は「実行可能」として扱えません。ここでは何も保存・確定しません。
      </p>
      <div className="tste-table-wrap">
        <table className="tste-table">
          <thead>
            <tr>
              <th scope="col">Role</th>
              <th scope="col">担当</th>
              <th scope="col">Stretch</th>
            </tr>
          </thead>
          <tbody>
            {stored.roles.map((role) => {
              const row = draft[role.roleId] ?? {
                isStretch: false,
                personId: "",
              };
              return (
                <tr key={role.roleId}>
                  <th scope="row">{role.title}</th>
                  <td>
                    <select
                      aria-label={`${role.title}の担当`}
                      onChange={(e) =>
                        change(role.roleId, {
                          isStretch: false,
                          personId: e.target.value,
                        })
                      }
                      value={row.personId}
                    >
                      <option value="">未配置</option>
                      {stored.people.map((p) => (
                        <option key={p.personId} value={p.personId}>
                          {p.pseudonym}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td>
                    <label className="tste-check">
                      <input
                        aria-label={`${role.title}を Stretch として配置`}
                        checked={row.isStretch}
                        disabled={row.personId === ""}
                        onChange={(e) =>
                          change(role.roleId, { isStretch: e.target.checked })
                        }
                        type="checkbox"
                      />
                      レビュー付き
                    </label>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div className="tste-actions-row">
        <button
          onClick={() => {
            setDraft(initialDraft(scenario));
            setTouched(false);
          }}
          type="button"
        >
          この案の構成に戻す
        </button>
      </div>

      {!touched ? (
        <p className="tste-muted">
          担当を変更すると、ここに判定が表示されます。
        </p>
      ) : check.isLoading ? (
        <p className="tste-muted" role="status">
          判定しています…
        </p>
      ) : check.isError ? (
        <p className="tste-error" role="alert">
          {tsteErrorText(check.error, "判定に失敗しました。")}
        </p>
      ) : result ? (
        <div aria-live="polite" className="tste-edit-result">
          <p
            className={`tste-feasibility tste-feasibility--${
              result.canMarkExecutable
                ? "ok"
                : result.evaluation.feasibility === "infeasible"
                  ? "violation"
                  : "pending"
            }`}
          >
            {FEASIBILITY_LABEL[result.evaluation.feasibility]}
          </p>
          <p>
            {result.canMarkExecutable
              ? "全条件が確認済みです。"
              : "この編集は実行可能な案として保存できません。理由は次のとおりです。"}
          </p>
          {open.length > 0 ? (
            <ul className="tste-open-list">
              {open.map((r) => (
                <li key={r.constraintId}>
                  <StatusBadge presentation={STATUS_PRESENTATION[r.status]} />{" "}
                  {r.roleId ? `${lookup.roleTitle(r.roleId)}: ` : ""}
                  {r.message}
                  {reasonNote(r.status, r.reasonCode) ? (
                    <span className="tste-muted">
                      {" "}
                      （{reasonNote(r.status, r.reasonCode)}）
                    </span>
                  ) : null}
                  {r.remedies.length > 0 ? (
                    <details>
                      <summary>対応案</summary>
                      <ul className="tste-plain-list">
                        {r.remedies.map((remedy) => (
                          <li key={remedy}>{remedy}</li>
                        ))}
                      </ul>
                    </details>
                  ) : null}
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
