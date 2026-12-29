"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useMemo, useState, useSyncExternalStore } from "react";

import {
  confirmTsteDecision,
  fetchTsteDecisions,
  fetchTsteRun,
  getTsteRole,
  recordTsteDecision,
  subscribeTsteIdentity,
  tsteErrorText,
  type DecisionKind,
  type StoredRun,
  type TsteRole,
} from "../../lib/api/tste";
import { AppRail } from "../shared/app-rail";
import { ConstraintPanel } from "./constraint-panel";
import { DecisionLog } from "./decision-log";
import { DECISION_KIND_LABEL, purposesLabel } from "./labels";
import { buildLookup } from "./lookup";
import { TeamTable } from "./team-table";
import { TsteNav } from "./tste-nav";

const KINDS: DecisionKind[] = ["recommend", "hold", "reject", "request_change"];
const DECIDERS: TsteRole[] = ["pl", "staffing"];

export function DecisionWorkspace() {
  const params = useSearchParams();
  const runId = params?.get("run") ?? null;
  const scenarioParam = params?.get("scenario") ?? null;
  const kindParam = params?.get("kind");
  const role = useSyncExternalStore(
    subscribeTsteIdentity,
    getTsteRole,
    () => "pl" as TsteRole,
  );
  const queryClient = useQueryClient();

  const [scenarioChoice, setScenarioChoice] = useState<string | null>(null);
  const [kind, setKind] = useState<DecisionKind>(
    KINDS.includes(kindParam as DecisionKind)
      ? (kindParam as DecisionKind)
      : "recommend",
  );
  const [rationale, setRationale] = useState("");
  const [edited, setEdited] = useState<Record<string, string> | null>(null);

  const runQuery = useQuery({
    enabled: runId !== null,
    queryFn: ({ signal }) => fetchTsteRun(runId ?? "", signal),
    queryKey: ["tste-run-by-id", runId],
    staleTime: Infinity,
  });
  const decisionsQuery = useQuery({
    enabled: runId !== null,
    queryFn: ({ signal }) => fetchTsteDecisions(runId ?? "", signal),
    queryKey: ["tste-decisions", runId],
  });

  const stored: StoredRun | undefined = runQuery.data;
  const lookup = useMemo(() => (stored ? buildLookup(stored) : null), [stored]);
  const scenarios = stored?.run.scenarios ?? [];
  const scenario =
    scenarios.find((s) => s.scenarioId === (scenarioChoice ?? scenarioParam)) ??
    scenarios[0];
  const original = useMemo(
    () =>
      Object.fromEntries(
        (scenario?.proposal.assignments ?? []).map((a) => [
          a.roleId,
          a.personId,
        ]),
      ),
    [scenario],
  );
  const team = edited ?? original;
  const changedRoles = Object.keys({ ...original, ...team }).filter(
    (roleId) => (original[roleId] ?? "") !== (team[roleId] ?? ""),
  );
  const isOverride = kind === "recommend" && changedRoles.length > 0;
  const canDecide = DECIDERS.includes(role);

  const needsRationale = kind !== "recommend" || isOverride;
  const rationaleMissing = needsRationale && rationale.trim() === "";
  const missingScenario = kind === "recommend" && !scenario;

  const originalAssignments = scenario?.proposal.assignments ?? [];
  const record = useMutation({
    mutationFn: () =>
      recordTsteDecision(runId ?? "", {
        assignments: isOverride
          ? Object.entries(team)
              .filter(([, personId]) => personId !== "")
              .map(([roleId, personId]) => {
                const before = originalAssignments.find(
                  (a) => a.roleId === roleId,
                );
                // Stretch review is kept only for the person who was proposed for it.
                return {
                  isStretch: before?.personId === personId && before.isStretch,
                  personId,
                  roleId,
                };
              })
          : null,
        kind,
        rationale: rationale.trim() === "" ? null : rationale.trim(),
        scenarioId: scenario?.scenarioId ?? null,
      }),
    onSuccess: () => {
      setRationale("");
      setEdited(null);
      void queryClient.invalidateQueries({
        queryKey: ["tste-decisions", runId],
      });
    },
  });

  const answer = useMutation({
    mutationFn: (input: {
      id: string;
      slot: string;
      response: "confirm" | "decline";
    }) => confirmTsteDecision(input.id, input.slot, input.response),
    onSuccess: () =>
      void queryClient.invalidateQueries({
        queryKey: ["tste-decisions", runId],
      }),
  });

  const loadError = runQuery.error ?? decisionsQuery.error;

  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">TEAM DESIGN · 07 DECISION WORKSPACE</p>
            <h1>決裁（Decision Log）</h1>
            <TsteNav current="decisions" />
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag tste-tag--shadow">
              Shadow Mode（実配置への書き込みなし）
            </span>
            <span className="tste-tag tste-tag--pending">架空データ</span>
          </div>
        </header>

        {runId === null ? (
          <section className="tste-card">
            <p>
              判断を記録する案を選んでください。
              <Link href="/tste/scenarios">シナリオ比較</Link>
              で案を開き、「Decision Log
              へ」から来ると、その案の判断を記録できます。
            </p>
          </section>
        ) : null}

        {loadError ? (
          <p className="tste-error" role="alert">
            {tsteErrorText(
              loadError,
              "読み込みに失敗しました。時間をおいて再度お試しください。",
            )}
          </p>
        ) : null}
        {runQuery.isLoading ? (
          <p className="tste-muted" role="status">
            読み込み中…
          </p>
        ) : null}

        {stored && lookup ? (
          <>
            <section aria-labelledby="tste-dw-scenario" className="tste-card">
              <h3 id="tste-dw-scenario">対象の案</h3>
              {scenarios.length === 0 ? (
                <p className="tste-muted">
                  この結果には案がありません。保留・却下・条件変更の依頼だけ記録できます。
                </p>
              ) : (
                <>
                  <div
                    className="tste-tabs"
                    role="radiogroup"
                    aria-label="対象の案"
                  >
                    {scenarios.map((s) => (
                      <label
                        className="tste-tab tste-tab--radio"
                        key={s.scenarioId}
                      >
                        <input
                          checked={scenario?.scenarioId === s.scenarioId}
                          name="tste-scenario"
                          onChange={() => {
                            setScenarioChoice(s.scenarioId);
                            setEdited(null);
                          }}
                          type="radio"
                        />
                        {purposesLabel(s.purposes)}
                        <span className="tste-muted">{s.scenarioId}</span>
                      </label>
                    ))}
                  </div>
                  {scenario ? (
                    <>
                      <TeamTable
                        lookup={lookup}
                        scenario={scenario}
                        stored={stored}
                      />
                      <ConstraintPanel lookup={lookup} scenario={scenario} />
                    </>
                  ) : null}
                </>
              )}
            </section>

            <section aria-labelledby="tste-dw-form" className="tste-card">
              <h3 id="tste-dw-form">判断を記録する</h3>
              <p
                className="tste-muted tste-note"
                data-testid="tste-dw-as-of-run"
              >
                判断の時点の評価（必須条件の判定など）は、この試算を作ったときのデータで行います。試算の後に承諾された支援や変わった希望は入りません。入れるには、シナリオ比較で試算し直してください。
              </p>
              {!canDecide ? (
                <p className="tste-warning" role="status">
                  このロールは判断を記録できません。判断できるのは PL と
                  Staffing です。
                </p>
              ) : (
                <>
                  <fieldset className="tste-fieldset">
                    <legend>判断の種類</legend>
                    <div className="tste-checks">
                      {KINDS.map((k) => (
                        <label className="tste-check" key={k}>
                          <input
                            checked={kind === k}
                            name="tste-kind"
                            onChange={() => setKind(k)}
                            type="radio"
                          />
                          {DECISION_KIND_LABEL[k]}
                        </label>
                      ))}
                    </div>
                  </fieldset>

                  {kind === "recommend" && scenario ? (
                    <fieldset className="tste-fieldset tste-team-pick">
                      <legend>
                        推薦するチーム（変更すると Override として記録されます）
                      </legend>
                      {stored.roles.map((r) => (
                        <label
                          className="tste-field tste-field--inline"
                          key={r.roleId}
                        >
                          <span>{r.title}</span>
                          <select
                            aria-label={`${r.title}の担当（推薦）`}
                            onChange={(e) =>
                              setEdited({ ...team, [r.roleId]: e.target.value })
                            }
                            value={team[r.roleId] ?? ""}
                          >
                            <option value="">未配置</option>
                            {stored.people.map((p) => (
                              <option key={p.personId} value={p.personId}>
                                {p.pseudonym}
                              </option>
                            ))}
                          </select>
                        </label>
                      ))}
                      {isOverride ? (
                        <p className="tste-muted" role="status">
                          AI の案から {changedRoles.length}{" "}
                          件変更しています。理由の入力が必要です。必須条件を満たさない構成は記録できません。
                        </p>
                      ) : null}
                    </fieldset>
                  ) : null}

                  <label className="tste-field">
                    <span>
                      判断の理由{needsRationale ? "（必須）" : "（任意）"}
                    </span>
                    <textarea
                      aria-label="判断の理由"
                      maxLength={1000}
                      onChange={(e) => setRationale(e.target.value)}
                      rows={4}
                      value={rationale}
                    />
                  </label>
                  <p className="tste-muted tste-note">
                    健康・家庭の事情、面談や相談の内容、性格や感情についての推測は書かないでください。
                    この欄は判断者の理由として記録され、監査ログには保存されません。
                  </p>

                  {record.isError ? (
                    <p className="tste-error" role="alert">
                      {tsteErrorText(record.error, "記録に失敗しました。")}
                    </p>
                  ) : null}
                  <div className="tste-actions-row">
                    <button
                      className="tste-primary-button"
                      disabled={
                        record.isPending || rationaleMissing || missingScenario
                      }
                      onClick={() => record.mutate()}
                      type="button"
                    >
                      {isOverride
                        ? "Override として記録"
                        : `${DECISION_KIND_LABEL[kind]}を記録`}
                    </button>
                    {rationaleMissing ? (
                      <span className="tste-muted">
                        理由を入力すると記録できます。
                      </span>
                    ) : null}
                  </div>
                </>
              )}
            </section>

            <section aria-labelledby="tste-dw-log" className="tste-card">
              <h3 id="tste-dw-log">判断の履歴</h3>
              {answer.isError ? (
                <p className="tste-error" role="alert">
                  {tsteErrorText(answer.error, "確認の記録に失敗しました。")}
                </p>
              ) : null}
              <DecisionLog
                busy={answer.isPending}
                decisions={decisionsQuery.data ?? []}
                lookup={lookup}
                onAnswer={(id, slot, response) =>
                  answer.mutate({ id, response, slot })
                }
              />
            </section>
          </>
        ) : null}

        <p className="tste-muted tste-note">
          ここで記録するのは「誰が・いつ・何を・なぜ判断したか」です。人事・Staffing
          システムには何も書き込まず、配置の確定もしません。
        </p>
      </main>
    </div>
  );
}
