"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useMemo, useState } from "react";

import {
  fetchTsteDatasets,
  fetchTsteOverview,
  recomputeTste,
  runTsteScenarios,
  tsteErrorText,
  type EvidenceLevel,
  type RecomputeResult,
  type ReplanEvent,
  type ReplanEventType,
  type StoredRun,
} from "../../lib/api/tste";
import { AppRail } from "../shared/app-rail";
import { ReplanDiffSection } from "./capability-diff-panel";
import { DiffPanel } from "./diff-panel";
import { FailurePanel } from "./failure-panel";
import { ImpactPanel } from "./impact-panel";
import { EVENT_LABEL, FEASIBILITY_LABEL, purposesLabel } from "./labels";
import { buildLookup, type RunLookup } from "./lookup";
import { TsteNav, useCanUse } from "./tste-nav";

const EVENT_TYPES: ReplanEventType[] = [
  "member_unavailable",
  "demand_surge",
  "location_change",
  "stretch_wish",
  "coordination_issue",
  "reviewer_unavailable",
  "synchronous_window",
  "skill_evidence_stale",
  "mentor_pending",
  "asset_reuse_permission_missing",
];
const LEVELS: EvidenceLevel[] = ["L1", "L2", "L3", "L4", "L5"];

function describe(event: ReplanEvent, lookup: RunLookup): string {
  const person = lookup.personName(event.personId);
  const role = event.roleId ? lookup.roleTitle(event.roleId) : "";
  switch (event.eventType) {
    case "member_unavailable":
      return `${person} が不在`;
    case "demand_surge":
      return `「${role}」の要求が増加`;
    case "location_change":
      return `${person} の勤務地を ${event.newLocation ?? ""} に変更`;
    case "stretch_wish":
      return `${person} が Stretch 希望を公開（${(event.skillIds ?? []).join("、")}）`;
    case "reviewer_unavailable":
      return `${person} がレビューできなくなった`;
    case "synchronous_window":
      return `${event.personId ? person : "全員"} の同期できる時間帯を ${event.coreHoursStart}:00〜${event.coreHoursEnd}:00 に変更`;
    case "skill_evidence_stale":
      return `${person} の根拠が期限切れ（${(event.skillIds ?? []).join("、")}）`;
    case "mentor_pending":
      return `支援（${event.offerId ?? ""}）の承諾が保留に戻った`;
    case "asset_reuse_permission_missing":
      return `資産（${event.assetId ?? ""}）の再利用許可が確認できなくなった`;
    default:
      return "拠点間の認識相違への対応";
  }
}

export function ReplanningStudio() {
  const [datasetChoice, setDatasetChoice] = useState<string | null>(null);
  const [nonce, setNonce] = useState(0);
  const [result, setResult] = useState<RecomputeResult | null>(null);

  const [eventType, setEventType] =
    useState<ReplanEventType>("member_unavailable");
  const [personId, setPersonId] = useState("");
  const [roleId, setRoleId] = useState("");
  const [extraHours, setExtraHours] = useState("0");
  const [extraSkill, setExtraSkill] = useState("");
  const [extraLevel, setExtraLevel] = useState<EvidenceLevel>("L2");
  const [extraReview, setExtraReview] = useState("0");
  const [newLocation, setNewLocation] = useState("");
  const [wishSkills, setWishSkills] = useState<string[]>([]);
  const [offerId, setOfferId] = useState("");
  const [assetId, setAssetId] = useState("");
  const [coreStart, setCoreStart] = useState("10");
  const [coreEnd, setCoreEnd] = useState("17");

  const datasets = useQuery({
    queryFn: ({ signal }) => fetchTsteDatasets(signal),
    queryKey: ["tste-datasets"],
  });
  const allowed = useCanUse("replanning");
  const datasetId = datasetChoice ?? datasets.data?.[0]?.datasetId ?? null;
  const overview = useQuery({
    enabled: allowed && datasetId !== null,
    queryFn: ({ signal }) => fetchTsteOverview(datasetId ?? "", signal),
    queryKey: ["tste-overview", datasetId],
  });
  const baseQuery = useQuery({
    enabled: allowed && datasetId !== null,
    gcTime: Infinity,
    queryFn: ({ signal }) => runTsteScenarios(datasetId ?? "", 0, signal),
    queryKey: ["tste-replan-base", datasetId, nonce],
    staleTime: Infinity,
  });

  const current: StoredRun | undefined = result?.after ?? baseQuery.data;
  const lookup = useMemo(
    () => (current ? buildLookup(current) : null),
    [current],
  );
  const skillIds = useMemo(
    () => [
      ...new Set(
        (overview.data?.roles ?? []).flatMap((r) =>
          r.requiredSkills.map((s) => s.skillId),
        ),
      ),
    ],
    [overview.data],
  );
  const locations = overview.data?.projects[0]?.workLocations ?? [];

  const recompute = useMutation({
    mutationFn: (event: ReplanEvent) =>
      recomputeTste(current?.runId ?? "", { events: [event] }),
    onSuccess: setResult,
  });

  const needsPerson = [
    "member_unavailable",
    "location_change",
    "stretch_wish",
    "reviewer_unavailable",
    "skill_evidence_stale",
  ].includes(eventType);
  const choosesPerson = needsPerson || eventType === "synchronous_window";
  const event: ReplanEvent | null = (() => {
    switch (eventType) {
      case "member_unavailable":
        return personId ? { eventType, personId } : null;
      case "location_change":
        return personId && newLocation.trim()
          ? { eventType, newLocation: newLocation.trim(), personId }
          : null;
      case "stretch_wish":
        return personId && wishSkills.length > 0
          ? { eventType, personId, skillIds: wishSkills }
          : null;
      case "reviewer_unavailable":
        return personId ? { eventType, personId } : null;
      case "skill_evidence_stale":
        return personId && wishSkills.length > 0
          ? { eventType, personId, skillIds: wishSkills }
          : null;
      case "mentor_pending":
        return offerId ? { eventType, offerId } : null;
      case "asset_reuse_permission_missing":
        return assetId ? { assetId, eventType } : null;
      case "synchronous_window": {
        const start = Number(coreStart);
        const end = Number(coreEnd);
        const valid =
          coreStart.trim() !== "" &&
          coreEnd.trim() !== "" &&
          Number.isInteger(start) &&
          Number.isInteger(end) &&
          start >= 0 &&
          end <= 24 &&
          end > start;
        return valid
          ? {
              eventType,
              coreHoursEnd: end,
              coreHoursStart: start,
              ...(personId ? { personId } : {}),
            }
          : null;
      }
      case "demand_surge": {
        const hours = Number(extraHours) || 0;
        const review = Number(extraReview) || 0;
        if (!roleId || !(hours > 0 || extraSkill || review > 0)) return null;
        return {
          eventType,
          extraHoursPerWeek: hours,
          extraReviewTouchpoints: review,
          ...(extraSkill
            ? { extraSkillId: extraSkill, extraSkillMinLevel: extraLevel }
            : {}),
          roleId,
        };
      }
      default:
        return { eventType };
    }
  })();

  const reset = () => {
    setResult(null);
    setNonce((n) => n + 1);
  };

  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">TEAM DESIGN · 06 DYNAMIC REPLANNING</p>
            <h1>再計画（What-if）</h1>
            <TsteNav current="replanning" />
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag tste-tag--shadow">
              Shadow Mode（実配置への書き込みなし）
            </span>
            <span className="tste-tag tste-tag--pending">架空データ</span>
          </div>
        </header>

        <section aria-label="変更イベント" className="tste-card tste-context">
          <label className="tste-field">
            <span>データセット</span>
            <select
              onChange={(e) => {
                setDatasetChoice(e.target.value);
                setResult(null);
              }}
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
            <span>起きたこと</span>
            <select
              aria-label="起きたこと"
              onChange={(e) => setEventType(e.target.value as ReplanEventType)}
              value={eventType}
            >
              {EVENT_TYPES.map((t) => (
                <option key={t} value={t}>
                  {EVENT_LABEL[t]}
                </option>
              ))}
            </select>
          </label>

          {choosesPerson && current ? (
            <label className="tste-field">
              <span>
                {eventType === "synchronous_window"
                  ? "対象のメンバー（空欄は全員）"
                  : "対象のメンバー"}
              </span>
              <select
                aria-label="対象のメンバー"
                onChange={(e) => setPersonId(e.target.value)}
                value={personId}
              >
                <option value="">
                  {eventType === "synchronous_window"
                    ? "全員"
                    : "選択してください"}
                </option>
                {current.people.map((p) => (
                  <option key={p.personId} value={p.personId}>
                    {p.pseudonym}
                  </option>
                ))}
              </select>
            </label>
          ) : null}

          {eventType === "demand_surge" && current ? (
            <div className="tste-form-grid">
              <label className="tste-field">
                <span>対象の Role</span>
                <select
                  aria-label="対象の Role"
                  onChange={(e) => setRoleId(e.target.value)}
                  value={roleId}
                >
                  <option value="">選択してください</option>
                  {current.roles.map((r) => (
                    <option key={r.roleId} value={r.roleId}>
                      {r.title}
                    </option>
                  ))}
                </select>
              </label>
              <label className="tste-field">
                <span>追加の稼働（h/週）</span>
                <input
                  aria-label="追加の稼働"
                  inputMode="numeric"
                  onChange={(e) => setExtraHours(e.target.value)}
                  value={extraHours}
                />
              </label>
              <label className="tste-field">
                <span>追加で必要なスキル（任意）</span>
                <select
                  aria-label="追加で必要なスキル"
                  onChange={(e) => setExtraSkill(e.target.value)}
                  value={extraSkill}
                >
                  <option value="">なし</option>
                  {skillIds.map((id) => (
                    <option key={id} value={id}>
                      {id}
                    </option>
                  ))}
                </select>
              </label>
              <label className="tste-field">
                <span>必要な水準</span>
                <select
                  aria-label="必要な水準"
                  disabled={extraSkill === ""}
                  onChange={(e) =>
                    setExtraLevel(e.target.value as EvidenceLevel)
                  }
                  value={extraLevel}
                >
                  {LEVELS.map((level) => (
                    <option key={level} value={level}>
                      {level} 以上
                    </option>
                  ))}
                </select>
              </label>
              <label className="tste-field">
                <span>追加のレビュー接点（回/週）</span>
                <input
                  aria-label="追加のレビュー接点"
                  inputMode="numeric"
                  onChange={(e) => setExtraReview(e.target.value)}
                  value={extraReview}
                />
              </label>
            </div>
          ) : null}

          {eventType === "location_change" ? (
            <label className="tste-field">
              <span>新しい勤務地</span>
              <input
                aria-label="新しい勤務地"
                list="tste-locations"
                onChange={(e) => setNewLocation(e.target.value)}
                value={newLocation}
              />
              <datalist id="tste-locations">
                {locations.map((l) => (
                  <option key={l} value={l} />
                ))}
              </datalist>
            </label>
          ) : null}

          {eventType === "mentor_pending" && current ? (
            <label className="tste-field">
              <span>承諾が保留に戻る支援</span>
              <select
                aria-label="承諾が保留に戻る支援"
                onChange={(e) => setOfferId(e.target.value)}
                value={offerId}
              >
                <option value="">選択してください</option>
                {current.offers.map((o) => (
                  <option key={o.offerId} value={o.offerId}>
                    {lookup?.personName(o.expertPersonId)}・
                    {o.skillIds.join("、")}
                  </option>
                ))}
              </select>
            </label>
          ) : null}

          {eventType === "asset_reuse_permission_missing" && current ? (
            <label className="tste-field">
              <span>許可が確認できなくなった資産</span>
              <select
                aria-label="許可が確認できなくなった資産"
                onChange={(e) => setAssetId(e.target.value)}
                value={assetId}
              >
                <option value="">選択してください</option>
                {(current.assets ?? []).map((a) => (
                  <option key={a.assetId} value={a.assetId}>
                    {a.name}
                  </option>
                ))}
              </select>
            </label>
          ) : null}

          {eventType === "synchronous_window" ? (
            <div className="tste-form-grid">
              <label className="tste-field">
                <span>開始（時）</span>
                <input
                  aria-label="開始"
                  inputMode="numeric"
                  onChange={(e) => setCoreStart(e.target.value)}
                  value={coreStart}
                />
              </label>
              <label className="tste-field">
                <span>終了（時）</span>
                <input
                  aria-label="終了"
                  inputMode="numeric"
                  onChange={(e) => setCoreEnd(e.target.value)}
                  value={coreEnd}
                />
              </label>
            </div>
          ) : null}

          {eventType === "stretch_wish" ||
          eventType === "skill_evidence_stale" ? (
            <fieldset className="tste-fieldset">
              <legend>
                {eventType === "stretch_wish"
                  ? "公開された Stretch 希望のスキル"
                  : "根拠が期限切れになったスキル"}
              </legend>
              <div className="tste-checks">
                {skillIds.map((id) => (
                  <label className="tste-check" key={id}>
                    <input
                      checked={wishSkills.includes(id)}
                      onChange={(e) =>
                        setWishSkills(
                          e.target.checked
                            ? [...wishSkills, id]
                            : wishSkills.filter((s) => s !== id),
                        )
                      }
                      type="checkbox"
                    />
                    {id}
                  </label>
                ))}
              </div>
              <p className="tste-muted tste-note">
                {eventType === "stretch_wish"
                  ? "本人が公開した希望のみを反映します。未公開の希望は使いません。"
                  : "期限切れは「未確認」として扱います。能力が足りないという意味ではありません。"}
              </p>
            </fieldset>
          ) : null}

          <div className="tste-actions-row">
            <button
              disabled={event === null || recompute.isPending || !current}
              onClick={() => event && recompute.mutate(event)}
              type="button"
            >
              この変更で再計算
            </button>
            <button
              disabled={recompute.isPending}
              onClick={reset}
              type="button"
            >
              変更を取り消して最初から
            </button>
          </div>
          {result && lookup ? (
            <div className="tste-applied">
              <strong>適用済みの変更:</strong>
              <ol className="tste-plain-list">
                {result.after.appliedEvents.map((e, index) => (
                  <li key={`${e.eventType}-${index}`}>{describe(e, lookup)}</li>
                ))}
              </ol>
            </div>
          ) : null}
        </section>

        {datasets.isError || baseQuery.isError || recompute.isError ? (
          <p className="tste-error" role="alert">
            {tsteErrorText(
              datasets.error ?? baseQuery.error ?? recompute.error,
              "読み込みまたは再計算に失敗しました。入力内容を確認してください。",
            )}
          </p>
        ) : null}
        {baseQuery.isLoading || recompute.isPending ? (
          <p className="tste-muted" role="status">
            計算しています…
          </p>
        ) : null}

        {current && lookup && result ? (
          <>
            {result.impact ? (
              <ImpactPanel impact={result.impact} lookup={lookup} />
            ) : null}
            <DiffPanel
              diff={result.diff}
              heading="シナリオの変化（変更前 → 変更後）"
              lookup={lookup}
            />
            <ReplanDiffSection
              after={result.after}
              baseRunId={result.baseRunId}
            />
            <FailurePanel lookup={lookup} stored={current} />
            {current.run.scenarios.length > 0 ? (
              <section
                aria-labelledby="tste-after-heading"
                className="tste-card"
              >
                <h3 id="tste-after-heading">変更後に作成できる案</h3>
                <ul className="tste-plain-list">
                  {current.run.scenarios.map((scenario) => (
                    <li key={scenario.scenarioId}>
                      <strong>{purposesLabel(scenario.purposes)}</strong>
                      <span className="tste-muted">{scenario.scenarioId}</span>
                      <span className="tste-muted">
                        {FEASIBILITY_LABEL[scenario.evaluation.feasibility]}
                      </span>
                    </li>
                  ))}
                </ul>
                <p className="tste-note">
                  <Link
                    href={`/tste/scenarios?run=${encodeURIComponent(current.runId)}`}
                  >
                    この結果をシナリオ比較画面で開く
                  </Link>
                </p>
              </section>
            ) : null}
          </>
        ) : null}

        <p className="tste-muted tste-note">
          この画面は変更の影響を示すだけで、配置の変更や確定は行いません。判断は
          PL / Staffing など権限を持つ人が行います。
        </p>
      </main>
    </div>
  );
}
