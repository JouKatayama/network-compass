"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, useSyncExternalStore } from "react";

import {
  createReviewCycle,
  fetchReviewCycle,
  fetchTsteDatasets,
  getTsteRole,
  subscribeTsteIdentity,
  tsteErrorText,
  type CycleAdjustment,
  type CycleReadiness,
  type CycleReason,
  type CycleRegistration,
  type CycleSearch,
  type CycleStop,
  type ReviewCycleView,
  type TsteRole,
} from "../../lib/api/tste";
import { AppRail } from "../shared/app-rail";
import { TsteNav, useCanUse } from "./tste-nav";
import { useFeatures } from "./use-features";

// ADR-024: one week's review coordination. Minutes and reasons per deliverable only: no person,
// no per-person total, no ranking. Nothing here decides anything; it says what the given time can
// and cannot cover, and why.

export const READINESS_LABEL: Record<CycleReadiness, string> = {
  covered: "足りている",
  short: "足りない",
  unknown: "確認できれば足りる",
};

export const SEARCH_LABEL: Record<CycleSearch, string> = {
  found: "全部に割り当てられた",
  incomplete: "途中で打ち切った（解なしとは言えない）",
  infeasible_proven: "与えた時間では足りないことが確かめられた",
  not_run: "まだ試していない",
};

export const STOP_LABEL: Record<CycleStop, string> = {
  choice_budget: "試す組合せの上限に達した",
  handoff_granularity: "引き渡しの時刻を枠の端だけで試した",
};

export const REASON_LABEL: Record<CycleReason, string> = {
  CAPACITY_CONFLICT: "使える時間が他の作業と重なっている",
  DEPENDENCY_OPEN: "先に必要な作業が終わっていない",
  NO_SLOT_BEFORE_DUE: "期限までに使える確定した時間が無い",
  PENDING_SUPPORT: "確認待ちの支援で足りる",
};

export const REGISTRATION_LABEL: Record<CycleRegistration, string> = {
  cancelled: "取消",
  deferred: "延期",
  in_scope: "対象",
  late_add: "後から追加",
};

export const ADJUSTMENT_LABEL: Record<CycleAdjustment, string> = {
  cancelled: "取消",
  correction: "訂正",
  deferred: "延期",
  initial: "最初の確定",
  late_add: "後から追加",
  revised_due: "再計画の期限",
};

const minutes = (n: number) => `${n} 分`;

function inZone(iso: string, zone: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat("ja-JP", {
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    month: "2-digit",
    timeZone: zone,
    year: "numeric",
  }).format(d);
}

/** The synthetic reference week (v10 appendix C). Synthetic keys only; no real person or work. */
export const SAMPLE_WEEK = {
  asOf: "2027-01-18T09:00:00+09:00",
  cycleId: "SYN-2027-W03",
  decisionBy: "2027-01-19T12:00:00+09:00",
  items: [
    {
      due: "2027-01-20T17:00:00+09:00",
      itemId: "A-DESIGN",
      parts: [
        {
          latest: "2027-01-19T15:00:00+09:00",
          minutes: 120,
          partId: "A-P",
          role: "prepare",
        },
        {
          independent: true,
          minutes: 240,
          partId: "A-R",
          requires: ["A-P"],
          role: "review",
        },
      ],
    },
    {
      due: "2027-01-22T17:00:00+09:00",
      itemId: "B-MIGRATE",
      parts: [{ minutes: 240, partId: "B-R", role: "review" }],
    },
  ],
  slots: [
    {
      minutes: 240,
      parts: ["A-R"],
      resource: "shared-01",
      slotId: "W",
      start: "2027-01-20T09:00:00+09:00",
    },
    {
      minutes: 240,
      parts: ["B-R"],
      resource: "shared-01",
      slotId: "T",
      start: "2027-01-21T09:00:00+09:00",
    },
  ],
};

function CycleBody({ view }: { view: ReviewCycleView }) {
  return (
    <>
      <section aria-labelledby="tste-cycle-summary" className="tste-card">
        <h3 id="tste-cycle-summary">
          {view.cycleId}（版 {view.revision} / 最新 {view.latestRevision}）
        </h3>
        <p className="tste-muted" data-testid="tste-cycle-meta">
          基準日時 {inZone(view.asOf, view.zone)}・判断期限{" "}
          {inZone(view.decisionBy, view.zone)}・{view.zone}・カレンダーの版{" "}
          {view.calendarVersion}
          {view.sourceClass === "hypothetical" ? "・仮定を含む" : ""}
          {view.environment === "synthetic" ? "・架空データ" : ""}
        </p>
        <p data-testid="tste-cycle-search">
          探索: {SEARCH_LABEL[view.search]}
          {view.stoppedBecause
            ? `（${STOP_LABEL[view.stoppedBecause]}。試した組合せ ${view.choicesTried} / ${view.choicesTotal}）`
            : ""}
        </p>
        <p className="tste-muted" data-testid="tste-cycle-totals">
          対象 {view.totals.registered} 件のうち、足りている{" "}
          {view.totals.covered}・確認できれば足りる {view.totals.unknown}
          ・足りない {view.totals.short}
        </p>
        <p className="tste-muted">
          支援の時間: 確定 {minutes(view.supportConfirmedMin)}・確認待ち{" "}
          {minutes(view.supportUnconfirmedMin)}
          （確認待ちは、足りている側には数えません）
        </p>
      </section>

      <section aria-labelledby="tste-cycle-items" className="tste-card">
        <h3 id="tste-cycle-items">成果物ごとの時間</h3>
        <div className="tste-table-wrap">
          <table className="tste-table tste-table--stack">
            <thead>
              <tr>
                <th scope="col">成果物</th>
                <th scope="col">当初の期限</th>
                <th scope="col">再計画の期限</th>
                <th scope="col">必要</th>
                <th scope="col">使える</th>
                <th scope="col">不足</th>
                <th scope="col">確認できた場合の不足</th>
                <th scope="col">状態</th>
                <th scope="col">理由</th>
              </tr>
            </thead>
            <tbody>
              {view.items.map((i) => (
                <tr data-testid="tste-cycle-item" key={i.itemId}>
                  <th scope="row">
                    {i.itemId}
                    {i.registration === "late_add"
                      ? `（${REGISTRATION_LABEL[i.registration]}）`
                      : ""}
                  </th>
                  <td data-label="当初の期限">{inZone(i.due, view.zone)}</td>
                  <td data-label="再計画の期限">
                    {i.revisedDue ? inZone(i.revisedDue, view.zone) : "—"}
                  </td>
                  <td data-label="必要">{minutes(i.needMin)}</td>
                  <td data-label="使える">{minutes(i.usableMin)}</td>
                  <td data-label="不足">{minutes(i.gapMin)}</td>
                  <td data-label="確認できた場合の不足">
                    {minutes(i.gapIfConfirmedMin)}
                  </td>
                  <td data-label="状態">{READINESS_LABEL[i.readiness]}</td>
                  <td data-label="理由">
                    {i.blockers.length === 0
                      ? "—"
                      : i.blockers.map((b) => REASON_LABEL[b]).join("・")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {view.notInScope.length > 0 ? (
          <p className="tste-muted" data-testid="tste-cycle-out">
            対象外（延期・取消）: {view.notInScope.join("、")}
          </p>
        ) : null}
        <p className="tste-muted tste-note">
          当初の期限は変わりません。期限を変えたときは、再計画の期限として別に残します。
          不足は、与えた時間で取りうる最小の量です。人の評価や順位ではありません。
        </p>
      </section>

      <section aria-labelledby="tste-cycle-history" className="tste-card">
        <h3 id="tste-cycle-history">版の履歴</h3>
        <ul className="tste-plain-list">
          {view.history.map((h) => (
            <li data-testid="tste-cycle-version" key={h.version}>
              版 {h.version}・{ADJUSTMENT_LABEL[h.adjustment]}・
              {inZone(h.createdAt, view.zone)}
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}

export function ReviewCycleScreen() {
  const canUse = useCanUse("capacity");
  const { reviewCycles } = useFeatures();
  const role = useSyncExternalStore(
    subscribeTsteIdentity,
    getTsteRole,
    () => "pl" as TsteRole,
  );
  const queryClient = useQueryClient();
  const [datasetChoice, setDatasetChoice] = useState<string | null>(null);
  const [cycleId, setCycleId] = useState(SAMPLE_WEEK.cycleId);
  const [revision, setRevision] = useState<number | undefined>(undefined);

  const enabled = canUse && reviewCycles === true;
  const datasets = useQuery({
    enabled,
    queryFn: ({ signal }) => fetchTsteDatasets(signal),
    queryKey: ["tste-datasets"],
  });
  const datasetId = datasetChoice ?? datasets.data?.[0]?.datasetId ?? null;
  const cycle = useQuery({
    enabled: enabled && datasetId !== null && cycleId.trim() !== "",
    queryFn: ({ signal }) =>
      fetchReviewCycle(datasetId ?? "", cycleId.trim(), revision, signal),
    queryKey: ["tste-review-cycle", datasetId, cycleId.trim(), revision],
  });
  const create = useMutation({
    mutationFn: () => createReviewCycle(datasetId ?? "", SAMPLE_WEEK),
    onSuccess: (view) => {
      queryClient.setQueryData(
        ["tste-review-cycle", datasetId, view.cycleId, undefined],
        view,
      );
    },
  });

  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">TEAM DESIGN · REVIEW CYCLE</p>
            <h1>週のレビュー調整</h1>
            <TsteNav current="capacity" />
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag tste-tag--shadow">Shadow Mode</span>
            <span className="tste-tag tste-tag--pending">架空データ</span>
          </div>
        </header>

        {!reviewCycles ? (
          <section className="tste-card" role="status">
            <p data-testid="tste-cycle-off">
              この環境では、週のレビュー調整は有効になっていません。
            </p>
          </section>
        ) : !canUse ? null : (
          <>
            <section aria-label="対象" className="tste-card tste-context">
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
              <label className="tste-field">
                <span>レビュー調整のID</span>
                <input
                  aria-label="レビュー調整のID"
                  maxLength={64}
                  onChange={(e) => {
                    setCycleId(e.target.value);
                    setRevision(undefined);
                  }}
                  value={cycleId}
                />
              </label>
              {cycle.data && cycle.data.latestRevision > 1 ? (
                <label className="tste-field">
                  <span>版</span>
                  <select
                    aria-label="版"
                    onChange={(e) =>
                      setRevision(
                        e.target.value === ""
                          ? undefined
                          : Number(e.target.value),
                      )
                    }
                    value={revision ?? ""}
                  >
                    <option value="">最新</option>
                    {cycle.data.history.map((h) => (
                      <option key={h.version} value={h.version}>
                        版 {h.version}
                      </option>
                    ))}
                  </select>
                </label>
              ) : null}
            </section>

            {cycle.isError ? (
              <p className="tste-error" role="alert">
                {tsteErrorText(cycle.error, "読み込めませんでした。")}
              </p>
            ) : null}
            {create.isError ? (
              <p className="tste-error" role="alert">
                {tsteErrorText(create.error, "登録できませんでした。")}
              </p>
            ) : null}

            {cycle.isPending && enabled ? (
              <p className="tste-muted" role="status">
                読み込み中…
              </p>
            ) : cycle.data === null ? (
              <section className="tste-card" data-testid="tste-cycle-none">
                <p>このIDのレビュー調整はまだありません。</p>
                {role === "pl" && cycleId.trim() === SAMPLE_WEEK.cycleId ? (
                  <button
                    disabled={create.isPending}
                    onClick={() => create.mutate()}
                    type="button"
                  >
                    合成の基準週（SYN-2027-W03）を登録する
                  </button>
                ) : null}
              </section>
            ) : cycle.data ? (
              <CycleBody view={cycle.data} />
            ) : null}
          </>
        )}
      </main>
    </div>
  );
}
