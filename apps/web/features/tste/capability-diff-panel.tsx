"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import {
  fetchTsteCapabilityDiff,
  fetchTsteRun,
  tsteErrorText,
  type AcceptanceStatus,
  type AssetAvailability,
  type ChangeKind,
  type ProjectionDiff,
  type RoleChange,
  type Scenario,
  type SkillCoverageStatus,
  type StoredRun,
} from "../../lib/api/tste";
import {
  EVIDENCE_LEVEL_LABEL,
  FEASIBILITY_LABEL,
  SKILL_STATUS_PRESENTATION,
  STATUS_PRESENTATION,
  purposesLabel,
} from "./labels";
import { useFeatures } from "./use-features";

interface Ref {
  runId: string;
  scenarioId: string;
}

interface Pair {
  title: string;
  from: Ref;
  to: Ref;
}

const CHANGE_LABEL: Record<ChangeKind, string> = {
  added: "追加",
  changed: "変更",
  removed: "外れた",
};

const SUPPORT_LABEL: Record<AcceptanceStatus, string> = {
  accepted: "承諾済み",
  declined: "辞退",
  pending: "承諾待ち（確定扱いにしない）",
};

const ASSET_LABEL: Record<AssetAvailability, string> = {
  pending_confirmation: "再利用の可否が未確認",
  requires_approval: "再利用の承認待ち",
  usable: "再利用できる",
};

const coverage = (status: SkillCoverageStatus | null) =>
  status ? SKILL_STATUS_PRESENTATION[status].label : "なし";

const arrow = (before: string, after: string) => `${before} → ${after}`;

function RoleChanges({ change }: { change: RoleChange }) {
  const lines: string[] = [];
  if (change.assigneeBefore !== change.assigneeAfter) {
    lines.push(
      `担当: ${arrow(change.assigneeBefore ?? "担当なし", change.assigneeAfter ?? "担当なし")}`,
    );
  }
  if (change.constraintBefore !== change.constraintAfter) {
    const label = (s: RoleChange["constraintBefore"]) =>
      s ? STATUS_PRESENTATION[s].label : "なし";
    lines.push(
      `判定: ${arrow(label(change.constraintBefore), label(change.constraintAfter))}`,
    );
  }
  for (const s of change.skills) {
    const level =
      s.verifiedLevelBefore !== s.verifiedLevelAfter
        ? `（確認済みの最高水準 ${arrow(
            s.verifiedLevelBefore
              ? EVIDENCE_LEVEL_LABEL[s.verifiedLevelBefore]
              : "なし",
            s.verifiedLevelAfter
              ? EVIDENCE_LEVEL_LABEL[s.verifiedLevelAfter]
              : "なし",
          )}）`
        : "";
    lines.push(
      `スキル ${s.skillId}: ${arrow(coverage(s.coverageBefore), coverage(s.coverageAfter))}${level}`,
    );
  }
  for (const s of change.support) {
    const detail =
      s.change === "changed"
        ? arrow(
            s.statusBefore ? SUPPORT_LABEL[s.statusBefore] : "なし",
            s.statusAfter ? SUPPORT_LABEL[s.statusAfter] : "なし",
          )
        : SUPPORT_LABEL[(s.statusAfter ?? s.statusBefore) as AcceptanceStatus];
    lines.push(
      `${s.expertLabel}の支援: ${CHANGE_LABEL[s.change]}（${detail}）`,
    );
  }
  for (const a of change.assets) {
    const detail =
      a.change === "changed"
        ? arrow(
            a.availabilityBefore ? ASSET_LABEL[a.availabilityBefore] : "なし",
            a.availabilityAfter ? ASSET_LABEL[a.availabilityAfter] : "なし",
          )
        : ASSET_LABEL[
            (a.availabilityAfter ?? a.availabilityBefore) as AssetAvailability
          ];
    lines.push(`資産 ${a.name}: ${CHANGE_LABEL[a.change]}（${detail}）`);
  }
  for (const b of change.backups) {
    lines.push(`副担当（案）${b.label}: ${CHANGE_LABEL[b.change]}`);
  }
  return (
    <li>
      <strong>{change.title}</strong>
      <ul>
        {lines.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
    </li>
  );
}

function Summary({ diff }: { diff: ProjectionDiff }) {
  const feasibility = (value: string) =>
    FEASIBILITY_LABEL[value as keyof typeof FEASIBILITY_LABEL] ?? value;
  return (
    <div className="tste-muted tste-note">
      <p>
        実行可否:{" "}
        {arrow(
          feasibility(diff.feasibilityBefore),
          feasibility(diff.feasibilityAfter),
        )}
      </p>
      <p>
        スキルの状態:{" "}
        {diff.skillStatusCounts
          .map(
            (c) =>
              `${SKILL_STATUS_PRESENTATION[c.coverage].label} ${c.before} → ${c.after}`,
          )
          .join("、")}
      </p>
      <p>
        承諾待ちの支援 {diff.pendingSupportBefore} → {diff.pendingSupportAfter}
        ・見直し {diff.interventionsBefore} → {diff.interventionsAfter}
        ・変わらない Role {diff.unchangedRoles} 件
      </p>
    </div>
  );
}

function DiffBody({ pair }: { pair: Pair }) {
  const diff = useQuery({
    queryFn: ({ signal }) =>
      fetchTsteCapabilityDiff(pair.from, pair.to, signal),
    queryKey: ["tste-capability-diff", pair.from, pair.to],
    staleTime: 0,
  });
  return (
    <div>
      <h4>{pair.title}</h4>
      {diff.isLoading ? (
        <p className="tste-muted" role="status">
          読み込み中…
        </p>
      ) : null}
      {diff.isError ? (
        <p className="tste-error" role="alert">
          {tsteErrorText(diff.error, "違いを表示できませんでした。")}
        </p>
      ) : null}
      {diff.data ? (
        <>
          <Summary diff={diff.data} />
          {diff.data.roles.length === 0 ? (
            <p className="tste-muted">能力・担当・支援に違いはありません。</p>
          ) : (
            <ul className="tste-plain-list">
              {diff.data.roles.map((change) => (
                <RoleChanges change={change} key={change.roleId} />
              ))}
            </ul>
          )}
        </>
      ) : null}
    </div>
  );
}

function DiffGroup({ heading, pairs }: { heading: string; pairs: Pair[] }) {
  const [open, setOpen] = useState(false);
  return (
    <section aria-labelledby="tste-capdiff-heading" className="tste-card">
      <h3 id="tste-capdiff-heading">{heading}</h3>
      <p className="tste-muted tste-note">
        二つの案の根拠ネットワークを突き合わせ、変わった点だけを示します。どちらが良いかは判断しません。
      </p>
      <div className="tste-actions-row">
        <button
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
          type="button"
        >
          {open ? "能力の違いを閉じる" : "能力の違いを表示"}
        </button>
      </div>
      {open ? (
        <>
          {pairs.length === 0 ? (
            <p className="tste-muted" role="status">
              比べる案がありません。
            </p>
          ) : (
            pairs.map((pair) => (
              <DiffBody
                key={`${pair.from.runId}-${pair.from.scenarioId}-${pair.to.runId}-${pair.to.scenarioId}`}
                pair={pair}
              />
            ))
          )}
        </>
      ) : null}
    </section>
  );
}

/** Two or more options of one run, each set against the first. */
export function CompareDiffSection({
  runId,
  scenarios,
}: {
  runId: string;
  scenarios: Scenario[];
}) {
  const { capabilityGraph } = useFeatures();
  if (!capabilityGraph || scenarios.length < 2) return null;
  const [first, ...others] = scenarios;
  if (!first) return null;
  return (
    <DiffGroup
      heading="案どうしの能力の違い"
      pairs={others.map((other) => ({
        from: { runId, scenarioId: first.scenarioId },
        title: `${purposesLabel(first.purposes)} → ${purposesLabel(other.purposes)}`,
        to: { runId, scenarioId: other.scenarioId },
      }))}
    />
  );
}

function purposeKey(scenario: Scenario): string {
  return [...scenario.purposes].sort().join("+");
}

/** The same purpose before and after a replan. */
export function ReplanDiffSection({
  baseRunId,
  after,
}: {
  baseRunId: string;
  after: StoredRun;
}) {
  const { capabilityGraph } = useFeatures();
  const [open, setOpen] = useState(false);
  const base = useQuery({
    enabled: capabilityGraph && open,
    queryFn: ({ signal }) => fetchTsteRun(baseRunId, signal),
    queryKey: ["tste-replan-diff-base", baseRunId],
    staleTime: Infinity,
  });
  if (!capabilityGraph) return null;
  const pairs: Pair[] = (base.data?.run.scenarios ?? []).flatMap((before) => {
    const same = after.run.scenarios.find(
      (s) => purposeKey(s) === purposeKey(before),
    );
    return same
      ? [
          {
            from: { runId: baseRunId, scenarioId: before.scenarioId },
            title: `${purposesLabel(same.purposes)}（変更前 → 変更後）`,
            to: { runId: after.runId, scenarioId: same.scenarioId },
          },
        ]
      : [];
  });
  const beforeScenarios = base.data?.run.scenarios ?? [];
  const matched = new Set(pairs.map((p) => p.from.scenarioId));
  const beforeOnly = beforeScenarios
    .filter((s) => !matched.has(s.scenarioId))
    .map((s) => purposesLabel(s.purposes));
  const beforeKeys = new Set(beforeScenarios.map(purposeKey));
  const afterOnly = after.run.scenarios
    .filter((s) => !beforeKeys.has(purposeKey(s)))
    .map((s) => purposesLabel(s.purposes));
  return (
    <section
      aria-labelledby="tste-replan-capdiff-heading"
      className="tste-card"
    >
      <h3 id="tste-replan-capdiff-heading">変更前後の能力の違い</h3>
      <p className="tste-muted tste-note">
        同じ目的の案どうしを、変更の前と後で突き合わせます。変わった点だけを示し、どちらが良いかは判断しません。
      </p>
      <div className="tste-actions-row">
        <button
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
          type="button"
        >
          {open ? "変更前後の違いを閉じる" : "変更前後の違いを表示"}
        </button>
      </div>
      {open ? (
        base.isLoading ? (
          <p className="tste-muted" role="status">
            読み込み中…
          </p>
        ) : base.isError ? (
          <p className="tste-error" role="alert">
            {tsteErrorText(base.error, "変更前の案を読み込めませんでした。")}
          </p>
        ) : pairs.length === 0 ? (
          <p className="tste-muted" role="status">
            変更の前後で共通する目的の案がないため、突き合わせられません。
          </p>
        ) : (
          pairs.map((pair) => (
            <DiffBody
              key={`${pair.from.scenarioId}-${pair.to.scenarioId}`}
              pair={pair}
            />
          ))
        )
      ) : null}
      {open && base.data && (beforeOnly.length > 0 || afterOnly.length > 0) ? (
        <p className="tste-muted tste-note">
          突き合わせられなかった案——
          {beforeOnly.length > 0
            ? `変更前だけにある案: ${beforeOnly.join("、")}`
            : ""}
          {beforeOnly.length > 0 && afterOnly.length > 0 ? "／" : ""}
          {afterOnly.length > 0
            ? `変更後だけにある案: ${afterOnly.join("、")}`
            : ""}
        </p>
      ) : null}
    </section>
  );
}
