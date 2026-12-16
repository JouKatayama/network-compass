"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import {
  fetchTsteCapabilityGraph,
  tsteErrorText,
  type AcceptanceStatus,
  type AssetAvailability,
  type EvidenceStatus,
  type GraphNode,
  type GraphNodeType,
  type GraphProjection,
  type InterventionView,
  type RoleCoverageView,
  type Severity,
} from "../../lib/api/tste";
import {
  EFFECT_DIRECTION_LABEL,
  EFFECT_METRIC_LABEL,
  EVIDENCE_LEVEL_LABEL,
  INTERVENTION_KIND_LABEL,
  INTERVENTION_STATUS,
  SKILL_STATUS_PRESENTATION,
  STATUS_PRESENTATION,
  SUPPORT_TYPE_LABEL,
  type StatusPresentation,
} from "./labels";
import { StatusBadge } from "./status-badge";
import { useFeatures } from "./use-features";

/** The kind of a node is shown by a shape and a word, never by colour alone. */
export const NODE_LABEL: Record<
  GraphNodeType,
  { glyph: string; label: string }
> = {
  asset: { glyph: "◈", label: "資産" },
  evidence: { glyph: "▲", label: "根拠" },
  intervention: { glyph: "▷", label: "見直し" },
  person: { glyph: "○", label: "担当" },
  project: { glyph: "▣", label: "プロジェクト" },
  role: { glyph: "◆", label: "Role" },
  skill: { glyph: "●", label: "スキル" },
  support_offer: { glyph: "◇", label: "支援" },
  task: { glyph: "■", label: "作業" },
};

export const EVIDENCE_STATUS_PRESENTATION: Record<
  EvidenceStatus,
  StatusPresentation
> = {
  expired: { glyph: "◌", label: "期限切れ", tone: "pending" },
  unknown: { glyph: "◌", label: "未確認", tone: "pending" },
  unverified: { glyph: "◌", label: "確認者なし", tone: "pending" },
  verified: { glyph: "✓", label: "確認済み", tone: "ok" },
};

export const SUPPORT_STATUS_PRESENTATION: Record<
  AcceptanceStatus,
  StatusPresentation
> = {
  accepted: { glyph: "✓", label: "承諾済み", tone: "ok" },
  declined: { glyph: "✕", label: "辞退", tone: "violation" },
  pending: {
    glyph: "◌",
    label: "承諾待ち（確定扱いにしない）",
    tone: "pending",
  },
};

export const ASSET_AVAILABILITY_PRESENTATION: Record<
  AssetAvailability,
  StatusPresentation
> = {
  pending_confirmation: {
    glyph: "◌",
    label: "再利用の可否が未確認（確認前は使えない）",
    tone: "pending",
  },
  requires_approval: {
    glyph: "⚑",
    label: "再利用の承認待ち（承認前は使えない）",
    tone: "approval",
  },
  usable: { glyph: "✓", label: "再利用できる", tone: "ok" },
};

const SEVERITY_LABEL: Record<Severity, string> = { hard: "必須", soft: "参考" };

/** UI-14: kinds a person may hide. Project and Role always stay, so the tree keeps its shape. */
export const FILTERABLE: readonly GraphNodeType[] = [
  "skill",
  "evidence",
  "support_offer",
  "asset",
  "person",
  "intervention",
  "task",
];

type Shown = ReadonlySet<GraphNodeType>;

function Kind({ type }: { type: GraphNodeType }) {
  const { glyph, label } = NODE_LABEL[type];
  return (
    <span className="tste-graph-kind">
      <span aria-hidden="true">{glyph}</span> {label}
    </span>
  );
}

function EvidenceLine({ node }: { node: GraphNode | undefined }) {
  const detail = node?.evidence;
  if (!node || !detail) return null;
  return (
    <li>
      <Kind type="evidence" /> {node.label}{" "}
      <StatusBadge presentation={EVIDENCE_STATUS_PRESENTATION[detail.status]} />
      <span className="tste-muted">
        {detail.verifiedAt ? ` 確認日 ${detail.verifiedAt}` : ""}
        {detail.validUntil ? ` ・期限 ${detail.validUntil}` : ""}
        {detail.provenance ? ` ・出典: ${detail.provenance}` : ""}
      </span>
      {detail.status !== "verified" ? (
        <span className="tste-muted">
          {" "}
          （能力が足りないという意味ではなく、確認が必要という意味です）
        </span>
      ) : null}
    </li>
  );
}

function InterventionLine({ item }: { item: InterventionView }) {
  return (
    <li>
      <Kind type="intervention" />{" "}
      <strong>{INTERVENTION_KIND_LABEL[item.kind]}</strong> {item.summary}{" "}
      <StatusBadge presentation={INTERVENTION_STATUS[item.status]} />
    </li>
  );
}

function RoleBranch({
  view,
  graph,
  shown,
}: {
  view: RoleCoverageView;
  graph: GraphProjection;
  shown: Shown;
}) {
  const nodes = new Map(graph.nodes.map((n) => [n.id, n]));
  const tasks = graph.edges
    .filter(
      (e) =>
        e.type === "TASK_REQUIRES_ROLE" && e.target === `role:${view.roleId}`,
    )
    .map((e) => nodes.get(e.source)?.label)
    .filter((label): label is string => Boolean(label));
  const changes = graph.interventions.filter((i) => i.roleId === view.roleId);
  return (
    <li>
      <Kind type="role" /> <strong>{view.title}</strong>
      {view.isCritical ? (
        <span className="tste-muted"> 必須 Role</span>
      ) : null}{" "}
      {view.constraintStatus ? (
        <StatusBadge
          presentation={STATUS_PRESENTATION[view.constraintStatus]}
        />
      ) : (
        <span className="tste-muted">担当なし</span>
      )}
      <ul>
        {view.assigneeLabel && shown.has("person") ? (
          <li>
            <Kind type="person" /> {view.assigneeLabel}
          </li>
        ) : null}
        {(shown.has("skill") ? view.skills : []).map((skill) => (
          <li key={skill.skillId}>
            <Kind type="skill" /> {skill.skillId}{" "}
            <span className="tste-muted">
              {SEVERITY_LABEL[skill.severity]}・
              {EVIDENCE_LEVEL_LABEL[skill.requiredLevel]} 以上
            </span>{" "}
            <StatusBadge
              presentation={SKILL_STATUS_PRESENTATION[skill.coverage]}
            />{" "}
            <span className="tste-muted">
              {skill.verifiedLevel
                ? `確認済みの最高水準: ${EVIDENCE_LEVEL_LABEL[skill.verifiedLevel]}`
                : "確認済みの水準はまだありません"}
            </span>
            {skill.evidenceIds.length > 0 && shown.has("evidence") ? (
              <ul>
                {skill.evidenceIds.map((id) => (
                  <EvidenceLine key={id} node={nodes.get(`evidence:${id}`)} />
                ))}
              </ul>
            ) : null}
          </li>
        ))}
        {(shown.has("support_offer") ? view.support : []).map((s) => (
          <li key={s.requestId}>
            <Kind type="support_offer" /> {s.expertLabel}の支援（
            {SUPPORT_TYPE_LABEL[s.supportType]}・{s.hoursPerWeek}h/週）{" "}
            <StatusBadge presentation={SUPPORT_STATUS_PRESENTATION[s.status]} />
          </li>
        ))}
        {(shown.has("asset") ? view.assets : []).map((a) => (
          <li key={`${a.assetId}-${a.skillId}`}>
            <Kind type="asset" /> {a.name}{" "}
            <span className="tste-muted">（{a.skillId} の補助）</span>{" "}
            <StatusBadge
              presentation={ASSET_AVAILABILITY_PRESENTATION[a.availability]}
            />
          </li>
        ))}
        {(shown.has("person") ? view.backups : []).map((b) => (
          <li key={b.personId}>
            <Kind type="person" /> 副担当（案）: {b.label}{" "}
            <span className="tste-muted">本人の合意はまだ取っていません</span>
            {b.evidenceIds.length > 0 && shown.has("evidence") ? (
              <ul>
                {b.evidenceIds.map((id) => (
                  <EvidenceLine key={id} node={nodes.get(`evidence:${id}`)} />
                ))}
              </ul>
            ) : null}
          </li>
        ))}
        {(shown.has("intervention") ? changes : []).map((item) => (
          <InterventionLine item={item} key={item.interventionId} />
        ))}
        {tasks.length > 0 && shown.has("task") ? (
          <li>
            <Kind type="task" /> {tasks.join("、")}
          </li>
        ) : null}
      </ul>
    </li>
  );
}

function Hierarchy({ graph, shown }: { graph: GraphProjection; shown: Shown }) {
  const projectOf = new Map(
    graph.edges
      .filter((e) => e.type === "PROJECT_HAS_ROLE")
      .map((e) => [e.target.replace("role:", ""), e.source]),
  );
  const teamWide = shown.has("intervention")
    ? graph.interventions.filter((i) => i.roleId === null)
    : [];
  return (
    <ul className="tste-graph-tree" aria-label="プロジェクトから根拠までの階層">
      {graph.nodes
        .filter((n) => n.type === "project")
        .map((project, index) => (
          <li key={project.id}>
            <Kind type="project" /> <strong>{project.label}</strong>
            <ul>
              {graph.roles
                .filter((r) => projectOf.get(r.roleId) === project.id)
                .map((view) => (
                  <RoleBranch
                    graph={graph}
                    key={view.roleId}
                    shown={shown}
                    view={view}
                  />
                ))}
              {index === 0
                ? teamWide.map((item) => (
                    <InterventionLine item={item} key={item.interventionId} />
                  ))
                : null}
            </ul>
          </li>
        ))}
    </ul>
  );
}

function Summary({ graph }: { graph: GraphProjection }) {
  const lines: string[] = [];
  if (graph.opportunity) {
    lines.push(
      `チーム外の支援 ${graph.opportunity.externalSupportCount} 件・再利用できる資産 ${graph.opportunity.assetReuseCount} 件`,
    );
  }
  if (graph.resilience) {
    lines.push(
      `単独の担当に頼る Role ${graph.resilience.singlePointsOfFailure} 件・副担当の案がある Role ${graph.roles.filter((r) => r.backups.length > 0).length} 件（全 ${graph.roles.length} 件）`,
    );
  }
  if (graph.blockedAssetRefs.length > 0) {
    lines.push(
      `再利用が許可されていない資産が ${graph.blockedAssetRefs.length} 件あり、利用できません（名称や内容は表示しません）`,
    );
  }
  if (lines.length === 0 && graph.expectedEffects.length === 0) return null;
  return (
    <div className="tste-muted tste-note">
      {lines.map((line) => (
        <p key={line}>{line}</p>
      ))}
      {graph.expectedEffects.length > 0 ? (
        <p>
          期待される変化（未検証の仮説。数値は示しません）:{" "}
          {graph.expectedEffects
            .map(
              (e) =>
                `${EFFECT_METRIC_LABEL[e.metric] ?? e.metric}は${EFFECT_DIRECTION_LABEL[e.direction]}`,
            )
            .join("、")}
        </p>
      ) : null}
    </div>
  );
}

function Legend() {
  return (
    <p className="tste-muted tste-note" aria-label="記号の見方">
      記号の見方:{" "}
      {(Object.keys(NODE_LABEL) as GraphNodeType[]).map((type) => (
        <span key={type}>
          <Kind type={type} />{" "}
        </span>
      ))}
      ／ 状態は記号と言葉で示します（✓ 充足・確認済み、◌ 確認待ち・未確認、✕
      未達・辞退）。
    </p>
  );
}

function KindFilter({
  shown,
  onToggle,
}: {
  shown: Shown;
  onToggle: (type: GraphNodeType) => void;
}) {
  return (
    <fieldset className="tste-fieldset tste-graph-filter">
      <legend>表示する種類</legend>
      {FILTERABLE.map((type) => (
        <label className="tste-field tste-field--inline" key={type}>
          <input
            checked={shown.has(type)}
            onChange={() => onToggle(type)}
            type="checkbox"
          />
          <Kind type={type} />
        </label>
      ))}
      <p className="tste-muted tste-note">
        プロジェクトと Role
        はいつも出します。スキルを隠すと、その下の根拠も隠れます。隠しても、判定は変わりません。
      </p>
    </fieldset>
  );
}

function GraphView({
  runId,
  scenarioId,
}: {
  runId: string;
  scenarioId: string;
}) {
  const [shown, setShown] = useState<Shown>(() => new Set(FILTERABLE));
  const toggle = (type: GraphNodeType) =>
    setShown((current) => {
      const next = new Set(current);
      if (next.has(type)) next.delete(type);
      else next.add(type);
      return next;
    });
  const graph = useQuery({
    queryFn: ({ signal }) =>
      fetchTsteCapabilityGraph(runId, scenarioId, signal),
    queryKey: ["tste-capability-graph", runId, scenarioId],
    staleTime: 0,
  });
  if (graph.isLoading)
    return (
      <p className="tste-muted" role="status">
        読み込み中…
      </p>
    );
  if (graph.isError)
    return (
      <p className="tste-error" role="alert">
        {tsteErrorText(graph.error, "根拠ネットワークを表示できませんでした。")}
      </p>
    );
  const data = graph.data;
  if (!data) return null;
  return (
    <>
      <Legend />
      <Summary graph={data} />
      <KindFilter onToggle={toggle} shown={shown} />
      <Hierarchy graph={data} shown={shown} />
      {data.warnings.map((w) => (
        <p className="tste-muted tste-note" key={w}>
          {w}
        </p>
      ))}
      <p className="tste-muted tste-note">
        投影 {data.projectionVersion}・ルール {data.rulesVersion}・用語集{" "}
        {data.taxonomyVersion}・入力の識別子 {data.snapshotHash.slice(0, 12)}
      </p>
    </>
  );
}

/** Shown only when the feature is on. Nothing is requested until the person opens it. */
export function CapabilityGraphSection({
  runId,
  scenarioId,
}: {
  runId: string;
  scenarioId: string;
}) {
  const [open, setOpen] = useState(false);
  const { capabilityGraph } = useFeatures();
  if (!capabilityGraph) return null;
  return (
    <section aria-labelledby="tste-graph-heading" className="tste-card">
      <h3 id="tste-graph-heading">根拠ネットワーク（読み取り専用）</h3>
      <p className="tste-muted tste-note">
        この案の判定を、Role・スキル・根拠・支援・資産・副担当のつながりとして写したものです。判定は変えません。人どうしの関係や点数は扱いません。
      </p>
      <div className="tste-actions-row">
        <button
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
          type="button"
        >
          {open ? "根拠ネットワークを閉じる" : "根拠ネットワークを表示"}
        </button>
      </div>
      {open ? <GraphView runId={runId} scenarioId={scenarioId} /> : null}
    </section>
  );
}
