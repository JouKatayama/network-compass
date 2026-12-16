"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import {
  fetchTsteCapabilityPlan,
  tsteErrorText,
  type AcceptanceStatus,
  type AssetAvailability,
  type Complement,
  type ComplementKind,
  type ComplementPlan,
  type GapPlan,
  type Scenario,
} from "../../lib/api/tste";
import {
  ASSET_AVAILABILITY_PRESENTATION,
  SUPPORT_STATUS_PRESENTATION,
} from "./capability-graph-panel";
import {
  EVIDENCE_LEVEL_LABEL,
  INTERVENTION_STATUS,
  SKILL_STATUS_PRESENTATION,
  purposesLabel,
  type StatusPresentation,
} from "./labels";
import { StatusBadge } from "./status-badge";
import { useFeatures } from "./use-features";

const KIND_LABEL: Record<ComplementKind, { glyph: string; label: string }> = {
  asset: { glyph: "◈", label: "資産の再利用" },
  backup: { glyph: "○", label: "副担当" },
  review: { glyph: "▷", label: "レビューの追加" },
  support: { glyph: "◇", label: "支援" },
};

const BACKUP_STATE: StatusPresentation = {
  glyph: "◌",
  label: "本人の合意は未取得（確定扱いにしない）",
  tone: "pending",
};

const UNKNOWN_STATE: StatusPresentation = {
  glyph: "◌",
  label: "状態を確認してください",
  tone: "pending",
};

function stateOf(item: Complement): StatusPresentation {
  switch (item.kind) {
    case "support":
      return (
        SUPPORT_STATUS_PRESENTATION[item.status as AcceptanceStatus] ??
        UNKNOWN_STATE
      );
    case "asset":
      return (
        ASSET_AVAILABILITY_PRESENTATION[item.status as AssetAvailability] ??
        UNKNOWN_STATE
      );
    case "backup":
      return BACKUP_STATE;
    case "review":
      return (
        INTERVENTION_STATUS[item.status as keyof typeof INTERVENTION_STATUS] ??
        UNKNOWN_STATE
      );
  }
}

function Item({ item, from }: { item: Complement; from?: string }) {
  const kind = KIND_LABEL[item.kind];
  return (
    <li>
      <span className="tste-graph-kind">
        <span aria-hidden="true">{kind.glyph}</span> {kind.label}
      </span>{" "}
      {item.label} <StatusBadge presentation={stateOf(item)} />
      {item.hoursPerWeek != null ? (
        <span className="tste-muted"> ・週 {item.hoursPerWeek} 時間</span>
      ) : null}
      {from ? <span className="tste-muted"> ・{from}</span> : null}
    </li>
  );
}

function Gap({
  gap,
  nameOf,
}: {
  gap: GapPlan;
  nameOf: (scenarioId: string) => string;
}) {
  return (
    <li className="tste-card" data-testid="plan-gap">
      <h4>
        {gap.roleTitle} <span className="tste-muted">／ {gap.skillId}</span>{" "}
        <StatusBadge presentation={SKILL_STATUS_PRESENTATION[gap.coverage]} />
      </h4>
      <p className="tste-muted tste-note">
        必要な水準 {EVIDENCE_LEVEL_LABEL[gap.requiredLevel]}（
        {gap.severity === "hard" ? "必須" : "参考"}）
        {gap.verifiedLevel
          ? ` ・確認済みの最高水準 ${EVIDENCE_LEVEL_LABEL[gap.verifiedLevel]}`
          : ""}
      </p>
      <h5>この案にある補完</h5>
      {gap.here.length ? (
        <ul>
          {gap.here.map((item) => (
            <Item item={item} key={`${item.kind}-${item.ref}`} />
          ))}
        </ul>
      ) : (
        <p className="tste-muted">この案には、補完の材料がありません。</p>
      )}
      <h5>ほかの案にある補完</h5>
      {gap.elsewhere.length ? (
        <>
          <ul>
            {gap.elsewhere.map((other) => (
              <Item
                from={`${nameOf(other.scenarioId)}の案`}
                item={other.complement}
                key={`${other.scenarioId}-${other.complement.kind}-${other.complement.ref}`}
              />
            ))}
          </ul>
          <p className="tste-muted tste-note">
            使うには、その案を選ぶか、条件を変えて再計画します。この案の判定は変わりません。
          </p>
        </>
      ) : (
        <p className="tste-muted">ほかの案にも、補完の材料がありません。</p>
      )}
    </li>
  );
}

/** Each complement once, however many gaps it helps with. */
function uniqueHere(plan: ComplementPlan): Complement[] {
  const seen = new Map<string, Complement>();
  for (const gap of plan.gaps)
    for (const item of gap.here) seen.set(`${item.kind}:${item.ref}`, item);
  return [...seen.values()];
}

/**
 * UI-15: where the complements already in this scenario stand, in words and counts only. No
 * progress rate, no percentage: an unanswered request is never counted as settled.
 */
function PlanSummary({ plan }: { plan: ComplementPlan }) {
  const hard = plan.gaps.filter((g) => g.severity === "hard").length;
  const items = uniqueHere(plan);
  const rows = new Map<
    string,
    { kind: string; state: string; count: number }
  >();
  for (const item of items) {
    const kind = KIND_LABEL[item.kind].label;
    const state = stateOf(item).label;
    const key = `${kind}|${state}`;
    const row = rows.get(key) ?? { count: 0, kind, state };
    row.count += 1;
    rows.set(key, row);
  }
  const support = items.filter((i) => i.kind === "support");
  const hoursWhere = (status: string) =>
    support
      .filter((i) => i.status === status)
      .reduce((n, i) => n + (i.hoursPerWeek ?? 0), 0);
  return (
    <div className="tste-plan-summary" data-testid="plan-summary">
      <p>
        必須の条件 {hard} 件・参考の条件 {plan.gaps.length - hard} 件
      </p>
      {rows.size > 0 ? (
        <table className="tste-table">
          <caption>この案にある補完の状態</caption>
          <thead>
            <tr>
              <th scope="col">種類</th>
              <th scope="col">状態</th>
              <th scope="col">件数</th>
            </tr>
          </thead>
          <tbody>
            {[...rows.values()].map((row) => (
              <tr key={`${row.kind}|${row.state}`}>
                <td>{row.kind}</td>
                <td>{row.state}</td>
                <td>{row.count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}
      {support.length > 0 ? (
        <p className="tste-muted" data-testid="plan-support-hours">
          支援の時間: 承諾済み 週 {hoursWhere("accepted")} 時間・承諾待ち 週{" "}
          {hoursWhere("pending")} 時間（承諾待ちは確定に数えません）
        </p>
      ) : null}
    </div>
  );
}

function PlanView({
  plan,
  nameOf,
}: {
  plan: ComplementPlan;
  nameOf: (scenarioId: string) => string;
}) {
  return (
    <>
      <p role="status">
        足りない・確認が要るスキル {plan.gaps.length} 件
        {plan.gaps.length
          ? `（どの案にも補完の材料がないもの ${plan.gapsWithoutAnyComplement} 件）`
          : ""}
      </p>
      {plan.gaps.length ? <PlanSummary plan={plan} /> : null}
      {plan.gaps.length ? (
        <ul className="tste-plain-list">
          {plan.gaps.map((gap) => (
            <Gap
              gap={gap}
              key={`${gap.roleId}-${gap.skillId}`}
              nameOf={nameOf}
            />
          ))}
        </ul>
      ) : (
        <p className="tste-muted">
          この案には、足りない・確認が要るスキルはありません。
        </p>
      )}
      {plan.warnings.map((w) => (
        <p className="tste-muted tste-note" key={w}>
          {w}
        </p>
      ))}
      <p className="tste-muted tste-note">
        計画 {plan.planVersion}・投影 {plan.projectionVersion}・ルール{" "}
        {plan.rulesVersion}・入力の識別子 {plan.snapshotHash.slice(0, 12)}
      </p>
    </>
  );
}

function PlanLoader({
  runId,
  scenarioId,
  scenarios,
}: {
  runId: string;
  scenarioId: string;
  scenarios: Scenario[];
}) {
  const plan = useQuery({
    queryFn: ({ signal }) => fetchTsteCapabilityPlan(runId, scenarioId, signal),
    queryKey: ["tste-capability-plan", runId, scenarioId],
    staleTime: 0,
  });
  if (plan.isLoading)
    return (
      <p className="tste-muted" role="status">
        読み込み中…
      </p>
    );
  if (plan.isError)
    return (
      <p className="tste-error" role="alert">
        {tsteErrorText(plan.error, "補完の計画を表示できませんでした。")}
      </p>
    );
  if (!plan.data) return null;
  const nameOf = (id: string) => {
    const found = scenarios.find((s) => s.scenarioId === id);
    return found ? purposesLabel(found.purposes) : "別";
  };
  return <PlanView nameOf={nameOf} plan={plan.data} />;
}

/** Shown only when the feature is on. Nothing is requested until the person opens it. */
export function CapabilityPlanSection({
  runId,
  scenarioId,
  scenarios,
}: {
  runId: string;
  scenarioId: string;
  scenarios: Scenario[];
}) {
  const [open, setOpen] = useState(false);
  const { capabilityGraph } = useFeatures();
  if (!capabilityGraph) return null;
  return (
    <section aria-labelledby="tste-plan-heading" className="tste-card">
      <h3 id="tste-plan-heading">補完の計画（読み取り専用）</h3>
      <p className="tste-muted tste-note">
        足りない・確認が要るスキルごとに、この案とほかの案がすでに持っている補完（支援・資産の再利用・副担当・レビューの追加）を並べたものです。新しい依頼や配置は作りません。判定は変えず、どれが良いかも示しません。
      </p>
      <div className="tste-actions-row">
        <button
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
          type="button"
        >
          {open ? "補完の計画を閉じる" : "補完の計画を表示"}
        </button>
      </div>
      {open ? (
        <PlanLoader
          runId={runId}
          scenarioId={scenarioId}
          scenarios={scenarios}
        />
      ) : null}
    </section>
  );
}
