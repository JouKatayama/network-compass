"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useMemo, useRef, useState, useSyncExternalStore } from "react";

import {
  fetchRunSupportRequests,
  fetchTsteDatasets,
  fetchTsteRun,
  getTsteRole,
  sendSupportRequest,
  subscribeTsteIdentity,
  recomputeTste,
  runTsteScenarios,
  tsteErrorText,
  type RecomputeResult,
  type RunSettings,
  type Scenario,
  type StoredRun,
  type TsteRole,
} from "../../lib/api/tste";
import { AppRail } from "../shared/app-rail";
import { CompareDiffSection } from "./capability-diff-panel";
import { CapabilityGraphSection } from "./capability-graph-panel";
import { CapabilityPlanSection } from "./capability-plan-panel";
import { ComparePanel } from "./compare-panel";
import { ConditionPanel } from "./condition-panel";
import { ConstraintPanel } from "./constraint-panel";
import { DiffPanel } from "./diff-panel";
import { EditPanel } from "./edit-panel";
import { ExplanationPanel } from "./explanation-panel";
import { FailurePanel } from "./failure-panel";
import {
  PURPOSE_HINT,
  formatPeriod,
  purposesLabel,
  reasonLabel,
} from "./labels";
import { buildLookup } from "./lookup";
import { OperatingPanel } from "./operating-panel";
import { ExtendedPanel } from "./extended-panel";
import { InterventionsPanel } from "./interventions-panel";
import { GuardrailStrip, ScenarioStatusStrip } from "./scenario-status-strip";
import {
  SentRequestsPanel,
  SupportRequestFields,
  type RequestDetails,
} from "./sent-requests-panel";
import { SupportPanel } from "./support-panel";
import { TeamTable } from "./team-table";
import { TradeoffPanel } from "./tradeoff-panel";
import { TsteNav, useCanUse } from "./tste-nav";

const MAX_COMPARE = 3;

function decisionHref(
  runId: string,
  scenarioId: string | undefined,
  kind: string | null,
): string {
  const query = new URLSearchParams({ run: runId });
  if (scenarioId) query.set("scenario", scenarioId);
  if (kind) query.set("kind", kind);
  return `/tste/decisions?${query.toString()}`;
}
/** UI-29: this scenario's weeks against permitted hours (read-only). */
function capacityHref(runId: string, scenarioId: string | undefined): string {
  const query = new URLSearchParams({ run: runId });
  if (scenarioId) query.set("scenario", scenarioId);
  return `/tste/capacity?${query.toString()}`;
}
const REQUESTERS: TsteRole[] = ["pl", "staffing"];

export function ScenarioStudio() {
  const [datasetChoice, setDatasetChoice] = useState<string | null>(null);
  const [seedInput, setSeedInput] = useState("0");
  const [seed, setSeed] = useState(0);
  const [nonce, setNonce] = useState(0);
  const [activeChoice, setActiveChoice] = useState<string | null>(null);
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [recomputed, setRecomputed] = useState<RecomputeResult | null>(null);
  const [showConditions, setShowConditions] = useState(false);
  const [showEdit, setShowEdit] = useState(false);
  const [paramDismissed, setParamDismissed] = useState(false);
  const [details, setDetails] = useState<RequestDetails>({
    neededBy: "",
    purpose: "",
  });
  const queryClient = useQueryClient();
  const role = useSyncExternalStore(
    subscribeTsteIdentity,
    getTsteRole,
    () => "pl" as TsteRole,
  );
  const allowed = useCanUse("scenarios");
  const runParam = useSearchParams()?.get("run") ?? null;
  const openedRunId = paramDismissed ? null : runParam;

  const datasets = useQuery({
    queryFn: ({ signal }) => fetchTsteDatasets(signal),
    queryKey: ["tste-datasets"],
  });
  const openedRun = useQuery({
    enabled: allowed && openedRunId !== null,
    queryFn: ({ signal }) => fetchTsteRun(openedRunId ?? "", signal),
    queryKey: ["tste-run-by-id", openedRunId],
    staleTime: Infinity,
  });
  const datasetId =
    datasetChoice ??
    openedRun.data?.datasetId ??
    datasets.data?.[0]?.datasetId ??
    null;
  const summary = datasets.data?.find((d) => d.datasetId === datasetId);

  // A run is stored and audited, so it is made only when someone asks for one (v10 §6.1):
  // opening or revisiting the page never generates scenarios by itself.
  const runQuery = useQuery({
    enabled: allowed && datasetId !== null && openedRunId === null && nonce > 0,
    gcTime: Infinity,
    queryFn: ({ signal }) => runTsteScenarios(datasetId ?? "", seed, signal),
    queryKey: ["tste-run", datasetId, seed, nonce],
    staleTime: Infinity,
  });

  const baseRun = openedRunId !== null ? openedRun.data : runQuery.data;
  const stored: StoredRun | undefined = recomputed?.after ?? baseRun;
  const lookup = useMemo(() => (stored ? buildLookup(stored) : null), [stored]);
  const scenarios = stored?.run.scenarios ?? [];
  const active: Scenario | undefined =
    scenarios.find((s) => s.scenarioId === activeChoice) ?? scenarios[0];
  const compared = compareIds
    .map((id) => scenarios.find((s) => s.scenarioId === id))
    .filter((s): s is Scenario => s !== undefined);

  const recompute = useMutation({
    mutationFn: (settings: RunSettings) =>
      recomputeTste((recomputed?.after ?? baseRun)?.runId ?? "", settings),
    onSuccess: (result) => {
      setRecomputed(result);
      setActiveChoice(null);
      setCompareIds([]);
    },
  });

  const sent = useQuery({
    enabled: stored !== undefined && REQUESTERS.includes(role),
    queryFn: ({ signal }) =>
      fetchRunSupportRequests(stored?.runId ?? "", signal),
    queryKey: ["tste-run-requests", stored?.runId, role],
  });
  const alreadySent = (offerId: string, roleId: string) =>
    (sent.data ?? []).some(
      (r) =>
        r.offerId === offerId &&
        r.roleId === roleId &&
        r.acceptanceStatus !== "declined" &&
        // A withdrawn request blocks no new request (D-log, UI-27).
        !r.withdrawnAt,
    );
  // Until the sent requests are known, nothing counts as unsent: a failed read must not look
  // like "none sent yet" and lead to the same request going out twice.
  const sentKnown = sent.isSuccess;
  const drafts = (sentKnown ? (active?.supportPlan ?? []) : []).filter(
    (r) =>
      r.isDraft === true &&
      r.acceptanceStatus === "pending" &&
      !alreadySent(r.offerId, r.roleId),
  );
  const sending = useRef(false);
  const requestSupport = useMutation({
    mutationFn: async () => {
      let count = 0;
      for (const draft of drafts) {
        await sendSupportRequest(stored?.runId ?? "", {
          hoursPerWeek: draft.hoursPerWeek,
          neededBy: details.neededBy || null,
          offerId: draft.offerId,
          purpose: details.purpose || null,
          roleId: draft.roleId,
        });
        count += 1;
      }
      return count;
    },
    onSettled: () => {
      sending.current = false;
      void queryClient.invalidateQueries({
        queryKey: ["tste-run-requests", stored?.runId],
      });
    },
  });
  const sendRequests = () => {
    // A second click before the button re-renders as busy must not send the drafts again.
    if (sending.current) return;
    sending.current = true;
    requestSupport.mutate();
  };

  const applySeed = () => {
    setRecomputed(null);
    setParamDismissed(true);
    const parsed = Number.parseInt(seedInput, 10);
    const next = Number.isFinite(parsed) && parsed >= 0 ? parsed : 0;
    setSeed(next);
    setSeedInput(String(next));
    setNonce((n) => n + 1);
  };

  const toggleCompare = (scenarioId: string) =>
    setCompareIds((ids) =>
      ids.includes(scenarioId)
        ? ids.filter((id) => id !== scenarioId)
        : ids.length >= MAX_COMPARE
          ? ids
          : [...ids, scenarioId],
    );

  const selectDataset = (id: string) => {
    setRecomputed(null);
    setParamDismissed(true);
    setDatasetChoice(id);
    setActiveChoice(null);
    setCompareIds([]);
  };

  const metadata = stored?.run.metadata;
  const counts = active?.evaluation.counts;

  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">TEAM DESIGN · 05 TEAM SCENARIO STUDIO</p>
            <h1>チーム設計シナリオ</h1>
            <p className="tste-muted tste-lede">
              複数のチーム案を同格に並べ、人が比べて選ぶための画面です。案は決まった手順の探索で作ります（AI
              が配置を決めることはありません）。
            </p>
            <TsteNav current="scenarios" />
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag tste-tag--shadow">
              Shadow Mode（実配置への書き込みなし）
            </span>
            {summary?.isFictitious ? (
              <span className="tste-tag tste-tag--pending">架空データ</span>
            ) : null}
          </div>
        </header>

        <section aria-label="案件の条件" className="tste-card tste-context">
          <label className="tste-field">
            <span>データセット</span>
            <select
              onChange={(e) => selectDataset(e.target.value)}
              value={datasetId ?? ""}
            >
              {(datasets.data ?? []).map((d) => (
                <option key={d.datasetId} value={d.datasetId}>
                  {d.name}
                </option>
              ))}
            </select>
          </label>
          {stored ? (
            <dl className="tste-context-grid">
              <div>
                <dt>案件</dt>
                <dd>{stored.project.name}</dd>
              </div>
              <div>
                <dt>期間</dt>
                <dd>{formatPeriod(stored.project.period)}</dd>
              </div>
              <div>
                <dt>案件の成果</dt>
                <dd>{stored.project.outcome}</dd>
              </div>
              <div>
                <dt>データ時点</dt>
                <dd>{summary?.asOf ?? metadata?.asOf}</dd>
              </div>
              <div>
                <dt>必須条件</dt>
                <dd>
                  {counts
                    ? `充足 ${counts.passed}／確認待ち ${counts.pendingConfirmation}／承認待ち ${counts.requiresApproval}／違反 ${counts.failed}`
                    : "—"}
                </dd>
              </div>
            </dl>
          ) : null}
        </section>

        {datasets.isError ||
        runQuery.isError ||
        openedRun.isError ||
        recompute.isError ? (
          <p className="tste-error" role="alert">
            {tsteErrorText(
              datasets.error ??
                runQuery.error ??
                openedRun.error ??
                recompute.error,
              "読み込みに失敗しました。時間をおいて再度お試しください。",
            )}
          </p>
        ) : null}
        {runQuery.isLoading ||
        datasets.isLoading ||
        openedRun.isLoading ||
        recompute.isPending ? (
          <p className="tste-muted" role="status">
            シナリオを探索しています…
          </p>
        ) : null}

        {!stored &&
        openedRunId === null &&
        nonce === 0 &&
        allowed &&
        datasetId !== null ? (
          <section aria-label="探索の開始" className="tste-card">
            <p>
              まだ探索していません。データセットと seed
              を確かめてから探索してください。探索の結果は記録に残ります。
            </p>
            <button
              className="tste-primary-button"
              onClick={applySeed}
              type="button"
            >
              シナリオを探索する
            </button>
          </section>
        ) : null}

        {stored && lookup ? (
          <>
            <FailurePanel lookup={lookup} stored={stored} />
            <ScenarioStatusStrip stored={stored} />
            {recomputed ? (
              <DiffPanel diff={recomputed.diff} lookup={lookup} />
            ) : null}
            {showConditions ? (
              <ConditionPanel
                busy={recompute.isPending}
                key={stored.runId}
                onApply={(settings) => recompute.mutate(settings)}
                stored={stored}
              />
            ) : null}

            {scenarios.length > 0 && active ? (
              <div className="tste-grid">
                <aside className="tste-col tste-col--left">
                  <SupportPanel lookup={lookup} scenario={active} />
                  <SentRequestsPanel
                    requests={sent.data ?? []}
                    runId={stored?.runId}
                  />
                  {stored.run.unavailablePurposes.length > 0 ? (
                    <section
                      aria-labelledby="tste-unavailable-heading"
                      className="tste-card"
                    >
                      <h3 id="tste-unavailable-heading">
                        生成できなかった目的
                      </h3>
                      <ul className="tste-plain-list">
                        {stored.run.unavailablePurposes.map((u) => (
                          <li key={u.purpose}>
                            <strong>{purposesLabel([u.purpose])}</strong>
                            <span className="tste-muted">
                              （{reasonLabel(u.reasonCode)}）
                            </span>
                            <p>{u.detail}</p>
                            <details>
                              <summary>安全な代替策</summary>
                              <ul className="tste-plain-list">
                                {u.safeAlternatives.map((alt) => (
                                  <li key={alt}>{alt}</li>
                                ))}
                              </ul>
                            </details>
                          </li>
                        ))}
                      </ul>
                    </section>
                  ) : null}
                </aside>

                <section
                  aria-label="シナリオ"
                  className="tste-col tste-col--center"
                >
                  <div
                    aria-label="シナリオの切り替え"
                    className="tste-tabs"
                    role="tablist"
                  >
                    {scenarios.map((s) => (
                      <button
                        aria-controls="tste-scenario-panel"
                        aria-selected={s.scenarioId === active.scenarioId}
                        className="tste-tab"
                        id={`tste-tab-${s.scenarioId}`}
                        key={s.scenarioId}
                        onClick={() => setActiveChoice(s.scenarioId)}
                        role="tab"
                        type="button"
                      >
                        {purposesLabel(s.purposes)}
                        <span className="tste-muted">{s.scenarioId}</span>
                      </button>
                    ))}
                  </div>
                  <div
                    aria-labelledby={`tste-tab-${active.scenarioId}`}
                    className="tste-card"
                    id="tste-scenario-panel"
                    role="tabpanel"
                  >
                    <p className="tste-purpose-hint">
                      {active.purposes.map((p) => PURPOSE_HINT[p]).join(" / ")}
                    </p>
                    {active.purposes.length > 1 ? (
                      <p className="tste-muted tste-note">
                        {purposesLabel(active.purposes)}{" "}
                        は同じ構成になったため、1つの案にまとめています。
                      </p>
                    ) : null}
                    {active.provisional ? (
                      <p className="tste-provisional" role="status">
                        暫定案:
                        探索が時間内に完了していません。最適性は保証されません。
                      </p>
                    ) : null}
                    <TeamTable
                      lookup={lookup}
                      scenario={active}
                      stored={stored}
                    />
                  </div>
                  <ConstraintPanel lookup={lookup} scenario={active} />
                  <ExplanationPanel
                    names={Object.fromEntries(
                      scenarios.map((s) => [
                        s.scenarioId,
                        purposesLabel(s.purposes),
                      ]),
                    )}
                    scenario={active}
                  />
                  <ExtendedPanel lookup={lookup} scenario={active} />
                  <InterventionsPanel lookup={lookup} scenario={active} />
                  {showEdit ? (
                    <EditPanel
                      key={`${stored.runId}-${active.scenarioId}`}
                      lookup={lookup}
                      scenario={active}
                      stored={stored}
                    />
                  ) : null}
                </section>

                <aside className="tste-col tste-col--right">
                  <TradeoffPanel metrics={active.metrics} />
                  {metadata ? (
                    <section
                      aria-labelledby="tste-run-heading"
                      className="tste-card"
                    >
                      <h3 id="tste-run-heading">探索の範囲と再現性</h3>
                      <dl className="tste-run-meta">
                        <div>
                          <dt>探索したチーム候補</dt>
                          <dd>
                            {metadata.candidateTeamsExamined} 件（ノード{" "}
                            {metadata.nodesExamined}）
                          </dd>
                        </div>
                        <div>
                          <dt>探索の完了</dt>
                          <dd>
                            {metadata.exhausted
                              ? "全探索"
                              : "範囲限定（最適性は保証されません）"}
                          </dd>
                        </div>
                        <div>
                          <dt>Snapshot</dt>
                          <dd>
                            <code>{metadata.snapshotHash.slice(0, 12)}</code>
                            ・seed {metadata.seed}
                          </dd>
                        </div>
                        <div>
                          <dt>版</dt>
                          <dd>
                            {metadata.rulesVersion} / {metadata.searchVersion}
                          </dd>
                        </div>
                      </dl>
                    </section>
                  ) : null}
                </aside>
              </div>
            ) : null}

            {active ? (
              <>
                <CapabilityGraphSection
                  key={`${stored.runId}-${active.scenarioId}`}
                  runId={stored.runId}
                  scenarioId={active.scenarioId}
                />
                <CapabilityPlanSection
                  key={`plan-${stored.runId}-${active.scenarioId}`}
                  runId={stored.runId}
                  scenarioId={active.scenarioId}
                  scenarios={stored.run.scenarios}
                />
              </>
            ) : null}
            <ComparePanel
              lookup={lookup}
              onRemove={toggleCompare}
              scenarios={compared}
              stored={stored}
            />
            <CompareDiffSection runId={stored.runId} scenarios={compared} />
            {stored.run.operatingImprovement &&
            !active?.interventions?.length ? (
              <OperatingPanel
                improvement={stored.run.operatingImprovement}
                lookup={lookup}
              />
            ) : null}
          </>
        ) : null}

        <footer className="tste-actions-bar">
          {stored && drafts.length > 0 && REQUESTERS.includes(role) ? (
            <SupportRequestFields
              minDate={summary?.asOf ?? metadata?.asOf}
              onChange={setDetails}
              value={details}
            />
          ) : null}
          <div className="tste-actions-row">
            <button
              disabled={!active}
              onClick={() => active && toggleCompare(active.scenarioId)}
              type="button"
            >
              {active && compareIds.includes(active.scenarioId)
                ? "比較から外す"
                : "この案を比較"}
            </button>
            <label className="tste-field tste-field--inline">
              <span>seed</span>
              <input
                inputMode="numeric"
                onChange={(e) => setSeedInput(e.target.value)}
                value={seedInput}
              />
            </label>
            <button
              disabled={datasetId === null}
              onClick={applySeed}
              type="button"
            >
              再計算
            </button>
            <button
              aria-pressed={showConditions}
              disabled={!stored}
              onClick={() => setShowConditions((v) => !v)}
              type="button"
            >
              条件変更
            </button>
            <button
              aria-pressed={showEdit}
              disabled={!active}
              onClick={() => setShowEdit((v) => !v)}
              type="button"
            >
              手動編集
            </button>
            {stored ? (
              <>
                <Link
                  className="tste-link-button"
                  href={decisionHref(stored.runId, active?.scenarioId, "hold")}
                >
                  保留
                </Link>
                <Link
                  className="tste-link-button"
                  href={decisionHref(stored.runId, active?.scenarioId, null)}
                >
                  Decision Log へ
                </Link>
                <Link
                  className="tste-link-button"
                  href={capacityHref(stored.runId, active?.scenarioId)}
                >
                  稼働の見通し
                </Link>
              </>
            ) : null}
            <button
              disabled={
                !stored ||
                drafts.length === 0 ||
                !sentKnown ||
                requestSupport.isPending ||
                !REQUESTERS.includes(role)
              }
              onClick={sendRequests}
              title="必要な支援を、登録済みの Expert へ依頼します。承諾されるまで確定した工数には数えません。"
              type="button"
            >
              支援を依頼{drafts.length > 0 ? `（${drafts.length}件）` : ""}
            </button>
          </div>
          {requestSupport.isSuccess ? (
            <p role="status">
              {requestSupport.data}
              件の支援依頼を送りました。承諾されたら「再計算」で確定した工数に反映されます。
            </p>
          ) : null}
          {stored && REQUESTERS.includes(role) && sent.isError ? (
            <p className="tste-error" role="alert">
              {tsteErrorText(
                sent.error,
                "送った支援依頼を読み込めませんでした。重複を避けるため、読み込めるまで依頼は送れません。",
              )}
            </p>
          ) : null}
          {requestSupport.isError ? (
            <p className="tste-error" role="alert">
              {tsteErrorText(
                requestSupport.error,
                "支援依頼を送れませんでした。",
              )}
            </p>
          ) : null}
          <p className="tste-muted tste-note">
            この画面は案を比較するための材料です。配置の確定は行わず、判断は PL
            / Staffing など権限を持つ人が行います。
            <Link href="/tste/projects"> Project &amp; Role Studio</Link>
          </p>
        </footer>
        <GuardrailStrip />
      </main>
    </div>
  );
}
