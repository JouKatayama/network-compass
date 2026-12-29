"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";

import {
  fetchCapacityPlan,
  fetchTsteRun,
  tsteErrorText,
  type CandidateKind,
  type CapacityPlan,
  type WeekState,
} from "../../lib/api/tste";
import { AppRail } from "../shared/app-rail";
import { purposesLabel } from "./labels";
import { TsteNav, useCanUse } from "./tste-nav";
import { useFeatures } from "./use-features";

// UI-29: one scenario's weeks against the hours people are permitted to work. Totals per week
// and hours per role only: no utilisation per person, no "overloaded" label, no absence or reason.

export const STATE_LABEL: Record<WeekState, string> = {
  peak: "ピーク（需要が許可された時間を超える）",
  unknown: "判断できない（許可された時間が未計測の人がいる）",
  within: "範囲内",
};

export const CANDIDATE_LABEL: Record<CandidateKind, string> = {
  accepted_support: "承諾済みの支援で補う案（承諾待ちは数えません）",
  shift_timing: "作業の時期をずらす案",
  split_review: "レビューの枠を分ける案",
};

const hours = (n: number) => `${Number.isInteger(n) ? n : n.toFixed(1)} 時間`;

function Weeks({ plan }: { plan: CapacityPlan }) {
  return (
    <section aria-labelledby="tste-cap-weeks" className="tste-card">
      <h3 id="tste-cap-weeks">週ごとの需要と許可された時間</h3>
      <p className="tste-muted" data-testid="tste-cap-summary">
        ピークの週 {plan.peakWeeks}・判断できない週 {plan.unknownWeeks}（全{" "}
        {plan.weeks.length} 週）
      </p>
      <div className="tste-table-wrap">
        <table className="tste-table tste-table--stack">
          <caption className="sr-only">週ごとの需要と許可された時間</caption>
          <thead>
            <tr>
              <th scope="col">週</th>
              <th scope="col">需要</th>
              <th scope="col">許可された時間</th>
              <th scope="col">未計測の人</th>
              <th scope="col">担当なしの役割</th>
              <th scope="col">状態</th>
            </tr>
          </thead>
          <tbody>
            {plan.weeks.map((w) => (
              <tr
                className={`tste-cap-week tste-cap-week--${w.state}`}
                data-testid="tste-cap-week"
                key={w.weekStart}
              >
                <th scope="row">
                  {w.weekStart}〜{w.weekEnd}
                </th>
                <td data-label="需要">{hours(w.demandHours)}</td>
                <td data-label="許可された時間">{hours(w.permittedHours)}</td>
                <td data-label="未計測の人">
                  {w.unmeasuredPeople > 0 ? `${w.unmeasuredPeople} 人` : "—"}
                </td>
                <td data-label="担当なしの役割">
                  {w.unassignedRoles > 0 ? `${w.unassignedRoles}` : "—"}
                </td>
                <td data-label="状態">{STATE_LABEL[w.state]}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="tste-muted tste-note">
        許可された時間は、業務上の上限として登録された時間です。1
        人は、いくつ役割を持っていても 1 回だけ数えます。未計測は 0
        でも無制限でもありません。
      </p>
    </section>
  );
}

function Roles({ plan }: { plan: CapacityPlan }) {
  return (
    <section aria-labelledby="tste-cap-roles" className="tste-card">
      <h3 id="tste-cap-roles">役割ごとの時間</h3>
      <div className="tste-table-wrap">
        <table className="tste-table tste-table--stack">
          <thead>
            <tr>
              <th scope="col">役割</th>
              <th scope="col">期間</th>
              <th scope="col">必要な時間（週）</th>
              <th scope="col">割り当て（週）</th>
              <th scope="col">支援（承諾済み）</th>
              <th scope="col">支援（承諾待ち）</th>
            </tr>
          </thead>
          <tbody>
            {plan.roles.map((r) => (
              <tr data-testid="tste-cap-role" key={r.roleId}>
                <th scope="row">{r.roleTitle}</th>
                <td data-label="期間">
                  {r.period.start}〜{r.period.end}
                </td>
                <td data-label="必要な時間（週）">
                  {hours(r.demandHoursPerWeek)}
                </td>
                <td data-label="割り当て（週）">
                  {r.allocatedHoursPerWeek === null
                    ? "担当なし"
                    : hours(r.allocatedHoursPerWeek)}
                </td>
                <td data-label="支援（承諾済み）">
                  {hours(r.supportConfirmedHours)}
                </td>
                <td data-label="支援（承諾待ち）">
                  {hours(r.supportPendingHours)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="tste-muted tste-note">
        承諾待ちの支援は、確定した時間には数えません。
      </p>
    </section>
  );
}

function Candidates({ plan, runId }: { plan: CapacityPlan; runId: string }) {
  const titles = new Map(plan.roles.map((r) => [r.roleId, r.roleTitle]));
  const decision = `/tste/decisions?${new URLSearchParams({ run: runId, scenario: plan.scenarioId }).toString()}`;
  return (
    <section aria-labelledby="tste-cap-candidates" className="tste-card">
      <h3 id="tste-cap-candidates">調整の候補（人が判断します）</h3>
      {plan.candidates.length === 0 ? (
        <p className="tste-muted" data-testid="tste-cap-no-candidates">
          ピークの週はありません。
          {plan.unknownWeeks > 0
            ? "判断できない週は、許可された時間を確かめてから見直してください。"
            : ""}
        </p>
      ) : (
        <ul className="tste-plain-list">
          {plan.candidates.map((c) => (
            <li data-testid="tste-cap-candidate" key={c.weekStart}>
              <strong>
                {c.weekStart} の週:{" "}
                {c.roleIds.map((id) => titles.get(id) ?? id).join("・")}
              </strong>
              <ul>
                {c.kinds.map((k) => (
                  <li key={k}>{CANDIDATE_LABEL[k]}</li>
                ))}
              </ul>
            </li>
          ))}
        </ul>
      )}
      <p className="tste-muted tste-note">
        候補は決まった型で、効果の数字はありません。配置は変わりません。どうするかは人が決め、
        <Link href={decision}>Decision Log</Link> に記録します。
      </p>
    </section>
  );
}

export function CapacityView() {
  const params = useSearchParams();
  const runId = params?.get("run") ?? null;
  const scenarioParam = params?.get("scenario") ?? null;
  const canUse = useCanUse("capacity");
  const [choice, setChoice] = useState<string | null>(null);

  const run = useQuery({
    enabled: canUse && runId !== null,
    queryFn: ({ signal }) => fetchTsteRun(runId ?? "", signal),
    queryKey: ["tste-run-by-id", runId],
    staleTime: Infinity,
  });
  const scenarios = run.data?.run.scenarios ?? [];
  const scenario =
    scenarios.find((s) => s.scenarioId === (choice ?? scenarioParam)) ??
    scenarios[0];
  const plan = useQuery({
    enabled: canUse && runId !== null && scenario !== undefined,
    queryFn: ({ signal }) =>
      fetchCapacityPlan(runId ?? "", scenario?.scenarioId ?? "", signal),
    queryKey: ["tste-capacity", runId, scenario?.scenarioId],
  });
  const error = run.error ?? plan.error;
  const { reviewCycles } = useFeatures();

  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">TEAM DESIGN · CAPACITY</p>
            <h1>稼働の見通し</h1>
            <TsteNav current="capacity" />
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag tste-tag--shadow">
              Shadow Mode（実配置への書き込みなし）
            </span>
            <span className="tste-tag tste-tag--pending">架空データ</span>
          </div>
        </header>

        {canUse ? (
          <>
            <p className="tste-muted tste-note" data-testid="tste-cap-scope">
              案ごとに、週の需要と、業務上許可された時間の合計を並べます。人ごとの稼働率・休暇・不在の理由は出しません。
            </p>
            {reviewCycles ? (
              <p className="tste-muted tste-note">
                週の中で、成果物ごとのレビューが期限までに間に合うかは
                <Link href="/tste/review-cycles">週のレビュー調整</Link>
                で確かめられます。
              </p>
            ) : null}

            {runId === null ? (
              <section className="tste-card">
                <p>
                  見たい案を選んでください。
                  <Link href="/tste/scenarios">シナリオ比較</Link>
                  で案を開き、「稼働の見通し」から来ると、その案の週ごとの見通しを出します。
                </p>
              </section>
            ) : null}

            {error ? (
              <p className="tste-error" role="alert">
                {tsteErrorText(error, "稼働の見通しを読み込めませんでした。")}
              </p>
            ) : null}
            {run.isLoading || plan.isLoading ? (
              <p className="tste-muted" role="status">
                読み込み中…
              </p>
            ) : null}

            {scenarios.length > 1 ? (
              <label className="tste-field tste-field--inline">
                <span>案</span>
                <select
                  aria-label="案"
                  onChange={(e) => setChoice(e.target.value)}
                  value={scenario?.scenarioId}
                >
                  {scenarios.map((s) => (
                    <option key={s.scenarioId} value={s.scenarioId}>
                      {purposesLabel(s.purposes)} {s.scenarioId}
                    </option>
                  ))}
                </select>
              </label>
            ) : null}

            {run.data && scenarios.length === 0 ? (
              <p className="tste-muted">この結果には案がありません。</p>
            ) : null}

            {plan.data && runId ? (
              <>
                <Weeks plan={plan.data} />
                <Roles plan={plan.data} />
                <Candidates plan={plan.data} runId={runId} />
              </>
            ) : null}
          </>
        ) : null}
      </main>
    </div>
  );
}
