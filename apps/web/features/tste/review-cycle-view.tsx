"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, useSyncExternalStore, type ReactNode } from "react";

import {
  createReviewCycle,
  fetchReviewCycle,
  fetchTsteDatasets,
  getTsteRole,
  subscribeTsteIdentity,
  tsteErrorText,
  type CycleAdjustment,
  type CyclePart,
  type CycleReadiness,
  type CycleReason,
  type CycleRegistration,
  type CycleSearch,
  type CycleStop,
  type ReviewCycleView,
  type TsteRole,
} from "../../lib/api/tste";
import Link from "next/link";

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

/** Minutes as hours and minutes, for reading at a glance ("2 時間", "1 時間 30 分", "45 分"). */
export function duration(n: number): string {
  const h = Math.floor(n / 60);
  const m = n % 60;
  if (h === 0) return `${m} 分`;
  return m === 0 ? `${h} 時間` : `${h} 時間 ${m} 分`;
}

const WEEKDAY = ["日", "月", "火", "水", "木", "金", "土"];

/** "2027-01-20" as "1/20（水）". The day is already read in the cycle's zone by the API. */
function dayLabel(day: string): string {
  const [y, m, d] = day.split("-").map(Number);
  if (!y || !m || !d) return day;
  const weekday = WEEKDAY[new Date(Date.UTC(y, m - 1, d)).getUTCDay()];
  return `${m}/${d}（${weekday}）`;
}

/** The calendar day of an instant in the cycle's zone, as YYYY-MM-DD. */
function localDay(iso: string, zone: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return new Intl.DateTimeFormat("en-CA", { timeZone: zone }).format(d);
}

function localTime(iso: string, zone: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat("ja-JP", {
    hour: "2-digit",
    minute: "2-digit",
    timeZone: zone,
  }).format(d);
}

const READINESS_TONE: Record<CycleReadiness, string> = {
  covered: "ok",
  short: "approval",
  unknown: "pending",
};

function Stat({
  label,
  note,
  testId,
  tone,
  value,
}: {
  label: string;
  note: string;
  testId?: string;
  tone?: "warn" | "ok";
  value: ReactNode;
}) {
  return (
    <div className="tste-cycle-stat" data-testid={testId}>
      <p className="tste-cycle-stat-label">{label}</p>
      <p
        className={`tste-cycle-stat-value${tone ? ` tste-cycle-stat-value--${tone}` : ""}`}
      >
        {value}
      </p>
      <p className="tste-muted tste-cycle-stat-note">{note}</p>
    </div>
  );
}

function DayGrid({ view }: { view: ReviewCycleView }) {
  const days = view.days;
  if (days.length === 0) return null;
  return (
    <section aria-labelledby="tste-cycle-days" className="tste-card">
      <div className="tste-cycle-head">
        <h3 id="tste-cycle-days">締切と割り当て</h3>
        <Link href="/tste/review-cycles/items">条件を見る</Link>
      </div>
      <p className="tste-muted">
        {dayLabel(days[0]!.day)}〜{dayLabel(days[days.length - 1]!.day)}・
        {view.zone}・確定した時間だけを数えます
      </p>
      <div className="tste-table-wrap">
        <table className="tste-table tste-table--stack tste-cycle-days">
          <caption className="sr-only">成果物ごと・日ごとの割り当て</caption>
          <thead>
            <tr>
              <th scope="col">成果物</th>
              {days.map((d) => (
                <th key={d.day} scope="col">
                  {dayLabel(d.day)}
                  {d.holiday ? "・休日" : ""}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {view.items.map((i) => {
              const due = i.revisedDue ?? i.due;
              const dueDay = localDay(due, view.zone);
              const byDay = new Map(i.byDay.map((d) => [d.day, d.minutes]));
              return (
                <tr data-testid="tste-cycle-day-row" key={i.itemId}>
                  <th scope="row">
                    {i.itemId}
                    <span className="tste-muted">
                      期限 {dayLabel(dueDay)} {localTime(due, view.zone)}
                    </span>
                  </th>
                  {days.map((d) => {
                    const got = byDay.get(d.day) ?? 0;
                    const isDue = d.day === dueDay;
                    const after = d.day > dueDay;
                    return (
                      <td
                        className={[
                          "tste-cycle-cell",
                          isDue ? "tste-cycle-cell--due" : "",
                          after ? "tste-cycle-cell--after" : "",
                          got > 0 ? "" : "tste-cycle-cell--empty",
                        ]
                          .filter(Boolean)
                          .join(" ")}
                        data-label={dayLabel(d.day)}
                        key={d.day}
                      >
                        {got > 0 ? (
                          <span
                            className={`tste-cycle-chip tste-cycle-chip--${READINESS_TONE[i.readiness]}`}
                          >
                            {duration(got)}
                          </span>
                        ) : (
                          <span aria-label="割り当てなし">—</span>
                        )}
                        {isDue ? (
                          <span className="tste-cycle-due">期限</span>
                        ) : null}
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="tste-muted tste-note">
        同じ不足になる割り当て方が他にもあるときは、決まった順で選んだ一つを示します。
        確認待ちの時間は、ここには入れません。
      </p>
    </section>
  );
}

function DecisionCard({ view }: { view: ReviewCycleView }) {
  const open = view.items.filter((i) => i.readiness !== "covered");
  return (
    <section
      aria-labelledby="tste-cycle-decide"
      className="tste-card tste-cycle-decide"
      data-testid="tste-cycle-decide"
    >
      <h3 id="tste-cycle-decide">判断が要ること</h3>
      {open.length === 0 ? (
        <p className="tste-muted">
          与えた時間で、対象の成果物はすべて足りています。
        </p>
      ) : (
        <>
          <ul className="tste-plain-list">
            {open.map((i) => (
              <li key={i.itemId}>
                <strong>{i.itemId}</strong>：不足 {duration(i.gapMin)}
                {i.readiness === "unknown"
                  ? "（確認できれば足りる）"
                  : i.gapIfConfirmedMin < i.gapMin
                    ? `（確認できれば ${duration(i.gapIfConfirmedMin)}）`
                    : ""}
                {i.blockers.length > 0 ? (
                  <span className="tste-muted">
                    {i.blockers.map((b) => REASON_LABEL[b]).join("・")}
                  </span>
                ) : null}
              </li>
            ))}
          </ul>
          <p className="tste-cycle-deadline">
            判断の期限 <strong>{inZone(view.decisionBy, view.zone)}</strong>
          </p>
          <p className="tste-muted">考えられる手（軽い順）</p>
          <ol className="tste-cycle-options">
            <li>確認待ちの時間や支援を、確定してもらえるか確かめる</li>
            <li>
              <a href="/tste/scenarios">専門家に支援を依頼する</a>
              （承諾され、時間が確認されるまで数えません）
            </li>
            <li>再計画の期限を置く（当初の期限は変わらずに残ります）</li>
          </ol>
          <p className="tste-muted tste-note">
            どれを選ぶかは人が決めます。このツールは決めず、どこにも書き込みません。
          </p>
        </>
      )}
    </section>
  );
}

function CycleBody({ view }: { view: ReviewCycleView }) {
  const t = view.totals;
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
        <div className="tste-cycle-stats">
          <Stat
            label="対象の成果物"
            note={
              view.notInScope.length > 0
                ? `対象外 ${view.notInScope.length} 件は別に残します`
                : "当初の期限で数えます"
            }
            value={<>{t.registered} 件</>}
          />
          <Stat
            label="足りている成果物"
            note={`確認できれば足りる ${t.unknown}・足りない ${t.short}`}
            tone={t.covered === t.registered ? "ok" : undefined}
            value={
              <>
                {t.covered} / {t.registered}
              </>
            }
          />
          <Stat
            label="期限までの不足"
            note="確定した時間だけで数えます"
            tone={t.gapMin > 0 ? "warn" : "ok"}
            value={duration(t.gapMin)}
          />
          <Stat
            label="使える時間 / 必要な時間"
            note={`確認待ちの支援 ${duration(view.supportUnconfirmedMin)} は含めません`}
            value={
              <>
                {duration(t.usableMin)} / {duration(t.needMin)}
              </>
            }
          />
        </div>
        <p className="tste-muted" data-testid="tste-cycle-totals">
          対象 {t.registered} 件のうち、足りている {t.covered}
          ・確認できれば足りる {t.unknown}・足りない {t.short}
        </p>
        <p className="tste-muted" data-testid="tste-cycle-search">
          探索: {SEARCH_LABEL[view.search]}
          {view.stoppedBecause
            ? `（${STOP_LABEL[view.stoppedBecause]}。試した組合せ ${view.choicesTried} / ${view.choicesTotal}）`
            : ""}
        </p>
      </section>

      <div className="tste-cycle-layout">
        <div className="tste-cycle-main">
          <DayGrid view={view} />

          <section aria-labelledby="tste-cycle-items" className="tste-card">
            <h3 id="tste-cycle-items">成果物ごとの状況</h3>
            <ul className="tste-plain-list tste-cycle-items">
              {view.items.map((i) => (
                <li
                  className="tste-cycle-item"
                  data-testid="tste-cycle-item"
                  key={i.itemId}
                >
                  <div className="tste-cycle-item-head">
                    <strong>
                      {i.itemId}
                      {i.registration === "late_add"
                        ? `（${REGISTRATION_LABEL[i.registration]}）`
                        : ""}
                    </strong>
                    <span
                      className={`tste-tag tste-tag--${READINESS_TONE[i.readiness]}`}
                    >
                      {READINESS_LABEL[i.readiness]}
                    </span>
                  </div>
                  <p className="tste-muted">
                    当初の期限 {inZone(i.due, view.zone)}
                    {i.revisedDue
                      ? `・再計画の期限 ${inZone(i.revisedDue, view.zone)}`
                      : ""}
                  </p>
                  <p>
                    使える {duration(i.usableMin)} / 必要 {duration(i.needMin)}
                    {i.gapMin > 0 ? `・不足 ${duration(i.gapMin)}` : ""}
                    {i.gapIfConfirmedMin !== i.gapMin
                      ? `（確認できた場合の不足 ${duration(i.gapIfConfirmedMin)}）`
                      : ""}
                  </p>
                  {i.blockers.length > 0 ? (
                    <p className="tste-muted">
                      理由: {i.blockers.map((b) => REASON_LABEL[b]).join("・")}
                    </p>
                  ) : null}
                </li>
              ))}
            </ul>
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

          <details className="tste-card tste-cycle-detail">
            <summary>分単位の表で見る</summary>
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
                  </tr>
                </thead>
                <tbody>
                  {view.items.map((i) => (
                    <tr key={i.itemId}>
                      <th scope="row">{i.itemId}</th>
                      <td data-label="当初の期限">
                        {inZone(i.due, view.zone)}
                      </td>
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
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </div>

        <aside className="tste-cycle-side">
          <DecisionCard view={view} />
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
            <p className="tste-muted tste-note">
              変えるたびに新しい版を足します。前の版は書き換えません。
            </p>
          </section>
          <section className="tste-card">
            <p className="tste-muted tste-note">
              支援の時間: 確定 {duration(view.supportConfirmedMin)}・確認待ち{" "}
              {duration(view.supportUnconfirmedMin)}
              （確認待ちは、足りている側には数えません）
            </p>
          </section>
        </aside>
      </div>
    </>
  );
}

const ROLE_LABEL: Record<string, string> = {
  prepare: "準備",
  review: "確認",
};

function endOf(iso: string, minutes: number): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Date(d.getTime() + minutes * 60_000).toISOString();
}

// A part with its time but waiting on work it requires is not "covered" yet.
const waiting = (part: CyclePart) =>
  part.gapMin === 0 && part.reasons.includes("DEPENDENCY_OPEN");

function partTone(part: CyclePart): string {
  if (part.gapMin > 0) return "approval";
  return waiting(part) ? "pending" : "ok";
}

function partLabel(part: CyclePart): string {
  if (part.gapMin > 0) return `${duration(part.gapMin)} 不足`;
  return waiting(part) ? "時間はある・前の作業待ち" : "足りている";
}

function PartBlock({ part, zone }: { part: CyclePart; zone: string }) {
  const conditions = [
    part.latest ? `${inZone(part.latest, zone)} までに終える` : null,
    part.requires.length > 0 ? `先に必要: ${part.requires.join("、")}` : null,
    part.independent ? "準備した人とは別の人が行う" : null,
    part.continuous
      ? "1 人がひと続きで行う"
      : part.singleAssignee
        ? "1 人が通して行う"
        : null,
  ].filter((c): c is string => c !== null);
  return (
    <li className="tste-cycle-part" data-testid="tste-cycle-part">
      <div className="tste-cycle-item-head">
        <strong>
          {ROLE_LABEL[part.role] ?? part.role}（{part.partId}）・
          {duration(part.minutes)}
        </strong>
        <span className={`tste-tag tste-tag--${partTone(part)}`}>
          {partLabel(part)}
        </span>
      </div>
      {conditions.length > 0 ? (
        <ul className="tste-cycle-conditions">
          {conditions.map((c) => (
            <li key={c}>{c}</li>
          ))}
        </ul>
      ) : null}
      <p className="tste-muted">
        確定した時間で {duration(part.allocatedMin)} / {duration(part.minutes)}
        {part.reasons.length > 0
          ? `・${part.reasons.map((r) => REASON_LABEL[r]).join("・")}`
          : ""}
      </p>
      {part.windows.length === 0 ? (
        <p className="tste-muted">使える時間枠はありません。</p>
      ) : (
        <ul className="tste-plain-list tste-cycle-windows">
          {part.windows.map((w) => (
            <li key={`${w.start}-${w.minutes}-${w.source}-${w.confirmed}`}>
              {inZone(w.start, zone)}〜
              {localTime(endOf(w.start, w.minutes), zone)}（
              {duration(w.minutes)}）
              <span className="tste-tag tste-tag--pending">
                {w.source === "support" ? "支援" : "予定の枠"}
              </span>
              <span
                className={`tste-tag tste-tag--${w.confirmed ? "ok" : "approval"}`}
              >
                {w.confirmed ? "確定" : "確認待ち（数えない）"}
              </span>
            </li>
          ))}
        </ul>
      )}
    </li>
  );
}

function ItemsBody({ view }: { view: ReviewCycleView }) {
  return (
    <div className="tste-cycle-layout">
      <div className="tste-cycle-main">
        {view.items.map((i) => (
          <section
            aria-labelledby={`tste-cycle-item-${i.itemId}`}
            className="tste-card"
            data-testid="tste-cycle-item-card"
            key={i.itemId}
          >
            <div className="tste-cycle-item-head">
              <h3 id={`tste-cycle-item-${i.itemId}`}>
                {i.itemId}
                {i.registration === "late_add"
                  ? `（${REGISTRATION_LABEL[i.registration]}）`
                  : ""}
              </h3>
              <span
                className={`tste-tag tste-tag--${READINESS_TONE[i.readiness]}`}
              >
                {READINESS_LABEL[i.readiness]}
              </span>
            </div>
            <p className="tste-muted">
              当初の期限 {inZone(i.due, view.zone)}
              {i.revisedDue
                ? `・再計画の期限 ${inZone(i.revisedDue, view.zone)}`
                : "・再計画の期限なし"}
            </p>
            <ul className="tste-plain-list tste-cycle-items">
              {i.parts.map((p) => (
                <PartBlock key={p.partId} part={p} zone={view.zone} />
              ))}
            </ul>
          </section>
        ))}
        {view.notInScope.length > 0 ? (
          <section className="tste-card">
            <p className="tste-muted" data-testid="tste-cycle-out">
              対象外（延期・取消）: {view.notInScope.join("、")}
              。消さずに残します。
            </p>
          </section>
        ) : null}
      </div>
      <aside className="tste-cycle-side">
        <section aria-labelledby="tste-cycle-rules" className="tste-card">
          <h3 id="tste-cycle-rules">時間の数え方</h3>
          <ul className="tste-cycle-conditions">
            <li>
              同じ人や枠の重なる時間は、案件や役割をまたいでも 1
              回だけ数えます。
            </li>
            <li>部分ごとの期限より後の時間は、その部分には数えません。</li>
            <li>確認待ちの時間は、足りている側に数えません。</li>
            <li>本人の希望や人どうしの関係は使いません。</li>
          </ul>
        </section>
        <section aria-labelledby="tste-cycle-search-h" className="tste-card">
          <h3 id="tste-cycle-search-h">探索の扱い</h3>
          <p data-testid="tste-cycle-search">
            {SEARCH_LABEL[view.search]}
            {view.stoppedBecause
              ? `（${STOP_LABEL[view.stoppedBecause]}。試した組合せ ${view.choicesTried} / ${view.choicesTotal}）`
              : ""}
          </p>
          <p className="tste-muted tste-note">
            割り当てられない成果物も一覧から外さず、まだ試していない・途中で打ち切った・足りないことが確かめられた、を分けて示します。
          </p>
        </section>
      </aside>
    </div>
  );
}

type CyclePage = "week" | "items";

const PAGES: { href: string; label: string; page: CyclePage }[] = [
  { href: "/tste/review-cycles", label: "週のレビュー", page: "week" },
  { href: "/tste/review-cycles/items", label: "成果物と条件", page: "items" },
];

export function ReviewCycleScreen({ page = "week" }: { page?: CyclePage }) {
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
            <h1>{page === "items" ? "成果物と条件" : "週のレビュー調整"}</h1>
            <TsteNav current="capacity" />
            <nav aria-label="レビュー調整の画面" className="tste-cycle-tabs">
              {PAGES.map((p) => (
                <Link
                  aria-current={p.page === page ? "page" : undefined}
                  href={p.href}
                  key={p.page}
                >
                  {p.label}
                </Link>
              ))}
            </nav>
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
                  className="tste-cycle-id"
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
              page === "items" ? (
                <ItemsBody view={cycle.data} />
              ) : (
                <CycleBody view={cycle.data} />
              )
            ) : null}
          </>
        )}
      </main>
    </div>
  );
}
