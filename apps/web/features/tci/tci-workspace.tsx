"use client";

import { useQuery } from "@tanstack/react-query";
import { useState, useSyncExternalStore } from "react";

import {
  DEMO_MEMBERS,
  fetchTciBrief,
  fetchTciExplanation,
  fetchTciFeatures,
  fetchTciProjects,
  fetchTciRecommendations,
  getTciActor,
  setTciActor,
  subscribeTciIdentity,
  tciErrorText,
  type BriefBlock,
  type BriefView,
  type EvidenceRef,
  type ReasonCode,
  type Recommendation,
} from "../../lib/api/tci";
import { AppRail } from "../shared/app-rail";

const REASON_LABEL: Record<ReasonCode, string> = {
  KNOWLEDGE_REUSE: "再利用できる資料",
  PROJECT_ONBOARDING: "参画したばかり",
  TASK_SKILL_RELEVANCE: "担当スキルに関連",
};

const BLOCK_GLYPH: Record<BriefBlock["kind"], string> = {
  decisions: "◆",
  goal_and_context: "●",
  must_read: "▲",
  my_assignments: "○",
  review_method: "■",
};

function useActor(): string {
  return useSyncExternalStore(subscribeTciIdentity, getTciActor, () => "");
}

function IdentitySwitch() {
  const actor = useActor();
  return (
    <div
      aria-label="操作者の切替（デモ用）"
      className="tste-role-switch"
      role="group"
    >
      <label className="tste-field tste-field--inline">
        <span>表示する人</span>
        <select
          aria-label="表示する人"
          onChange={(e) => setTciActor(e.target.value)}
          value={actor}
        >
          {DEMO_MEMBERS.map((m) => (
            <option key={m.id} value={m.id}>
              {m.label}
            </option>
          ))}
        </select>
      </label>
      <span className="tste-muted">
        デモ用の自己申告です。本人確認は未決定（ADR-016）のため、実データでは使えません。
      </span>
    </div>
  );
}

function Source({ evidence }: { evidence: EvidenceRef }) {
  return (
    <span className="tste-muted">
      {" "}
      出典: {evidence.title}・版 {evidence.version}・更新 {evidence.updatedAt}
    </span>
  );
}

function Block({ block }: { block: BriefBlock }) {
  return (
    <section
      aria-labelledby={`tci-block-${block.kind}`}
      className="tste-card"
      data-testid="tci-block"
    >
      <h3 id={`tci-block-${block.kind}`}>
        <span aria-hidden="true">{BLOCK_GLYPH[block.kind]}</span> {block.title}
      </h3>
      {block.items.length ? (
        <ul className="tste-plain-list">
          {block.items.map((item) => (
            <li key={`${item.evidence.sourceRef}-${item.text}`}>
              {item.text}
              <Source evidence={item.evidence} />
            </li>
          ))}
        </ul>
      ) : (
        <p className="tste-muted">{block.note ?? "情報未確認"}</p>
      )}
    </section>
  );
}

function BriefPanel({ projectId }: { projectId: string }) {
  const actor = useActor();
  const brief = useQuery({
    queryFn: ({ signal }) => fetchTciBrief(projectId, signal),
    queryKey: ["tci-brief", actor, projectId],
    staleTime: 0,
  });
  if (brief.isLoading)
    return (
      <p className="tste-muted" role="status">
        読み込み中…
      </p>
    );
  if (brief.isError)
    return (
      <p className="tste-error" role="alert">
        {tciErrorText(brief.error, "読み込みに失敗しました。")}
      </p>
    );
  const data: BriefView | undefined = brief.data;
  if (!data) return null;
  return (
    <section aria-labelledby="tci-brief-heading">
      <h2 id="tci-brief-heading">{data.projectName}：これまでの経緯</h2>
      <p className="tste-muted tste-note">
        各項目に、出典・版・更新日を付けています。出典のないことは書かず、「情報未確認」と表示します。
      </p>
      {data.blocks.map((block) => (
        <Block block={block} key={block.kind} />
      ))}
      <p className="tste-muted tste-note">
        {data.disclaimer} 方針 {data.policyVersion}・{data.asOf} 時点
      </p>
    </section>
  );
}

function Why({ id }: { id: string }) {
  const actor = useActor();
  const why = useQuery({
    queryFn: ({ signal }) => fetchTciExplanation(id, signal),
    queryKey: ["tci-why", actor, id],
    staleTime: 0,
  });
  if (why.isLoading)
    return (
      <p className="tste-muted" role="status">
        読み込み中…
      </p>
    );
  if (why.isError)
    return (
      <p className="tste-error" role="alert">
        {tciErrorText(why.error, "理由を表示できませんでした。")}
      </p>
    );
  if (!why.data) return null;
  return (
    <div className="tste-note" data-testid="tci-why">
      <ul className="tste-plain-list">
        {why.data.why.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      {why.data.unknownFields.map((u) => (
        <p className="tste-muted" key={u}>
          {u}
        </p>
      ))}
    </div>
  );
}

function Card({ item }: { item: Recommendation }) {
  const [open, setOpen] = useState(false);
  return (
    <li className="tste-card" data-testid="tci-recommendation">
      <h4>
        <span className="tste-graph-kind">{item.itemLabel}</span> {item.title}
      </h4>
      <p>
        {item.reasonCodes.map((c) => (
          <span className="tste-tag" key={c}>
            {REASON_LABEL[c]}
          </span>
        ))}{" "}
        {item.reasonText}
      </p>
      {item.reuseStatus === "permitted" ? (
        <p className="tste-muted">再利用が承認済みの資料です。</p>
      ) : null}
      <p className="tste-muted">
        {item.evidence.map((e) => (
          <Source evidence={e} key={e.sourceRef} />
        ))}
        {item.expiresAt ? `・${item.expiresAt} まで` : ""}
      </p>
      <div className="tste-actions-row">
        <button
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
          type="button"
        >
          {open ? "理由を閉じる" : "なぜこれが出ていますか"}
        </button>
      </div>
      {open ? <Why id={item.recommendationId} /> : null}
    </li>
  );
}

function RecommendationsPanel({ projectId }: { projectId: string }) {
  const actor = useActor();
  const recs = useQuery({
    queryFn: ({ signal }) => fetchTciRecommendations(projectId, signal),
    queryKey: ["tci-recommendations", actor, projectId],
    staleTime: 0,
  });
  return (
    <section aria-labelledby="tci-rec-heading">
      <h2 id="tci-rec-heading">あなたの担当に役立つ資料</h2>
      <p className="tste-muted tste-note">
        あなたの担当と、再利用が承認された資料の組み合わせだけを出します。人どうしを比べたり、並べたりはしません。見つかったことは、承認の代わりになりません。
      </p>
      {recs.isLoading ? (
        <p className="tste-muted" role="status">
          読み込み中…
        </p>
      ) : null}
      {recs.isError ? (
        <p className="tste-error" role="alert">
          {tciErrorText(recs.error, "読み込みに失敗しました。")}
        </p>
      ) : null}
      {recs.data && !recs.data.items.length ? (
        <p className="tste-muted">いま、出せる資料はありません。</p>
      ) : null}
      {recs.data?.items.length ? (
        <ul className="tste-plain-list">
          {recs.data.items.map((item) => (
            <Card item={item} key={item.recommendationId} />
          ))}
        </ul>
      ) : null}
      {recs.data?.hasMore ? (
        <p className="tste-muted tste-note">
          ほかにも候補があります。表示は 5 件までです。
        </p>
      ) : null}
    </section>
  );
}

function Projects() {
  const actor = useActor();
  const projects = useQuery({
    queryFn: ({ signal }) => fetchTciProjects(signal),
    queryKey: ["tci-projects", actor],
    staleTime: 0,
  });
  const [chosen, setChosen] = useState<string | null>(null);
  if (projects.isLoading)
    return (
      <p className="tste-muted" role="status">
        読み込み中…
      </p>
    );
  if (projects.isError)
    return (
      <p className="tste-error" role="alert">
        {tciErrorText(projects.error, "読み込みに失敗しました。")}
      </p>
    );
  const list = projects.data?.projects ?? [];
  if (!list.length)
    return (
      <p className="tste-card" role="note">
        あなたが参加している案件は、見つかりませんでした。
      </p>
    );
  const current =
    list.find((p) => p.projectId === chosen)?.projectId ??
    list[0]?.projectId ??
    "";
  return (
    <>
      {list.length > 1 ? (
        <label className="tste-field tste-field--inline">
          <span>案件</span>
          <select
            aria-label="案件"
            onChange={(e) => setChosen(e.target.value)}
            value={current}
          >
            {list.map((p) => (
              <option key={p.projectId} value={p.projectId}>
                {p.name}
              </option>
            ))}
          </select>
        </label>
      ) : null}
      <BriefPanel key={`b-${actor}-${current}`} projectId={current} />
      <RecommendationsPanel key={`r-${actor}-${current}`} projectId={current} />
    </>
  );
}

export function TciWorkspace() {
  const enabled = useQuery({
    queryFn: ({ signal }) => fetchTciFeatures(signal),
    queryKey: ["tci-features"],
    staleTime: Infinity,
  });
  return (
    <div className="app-shell">
      <AppRail />
      <main className="tste-page">
        <header className="tste-header">
          <div>
            <p className="page-kicker">TEAM CONTEXT · チームの文脈</p>
            <h1>案件の文脈と、役立つ資料</h1>
            <IdentitySwitch />
          </div>
          <div className="tste-header-badges">
            <span className="tste-tag tste-tag--shadow">Shadow Mode</span>
            <span className="tste-tag tste-tag--pending">合成データ</span>
          </div>
        </header>

        {enabled.isLoading ? (
          <p className="tste-muted" role="status">
            読み込み中…
          </p>
        ) : null}

        {enabled.data && !enabled.data.tci ? (
          <p className="tste-card" role="note">
            この環境では、チームの文脈は、まだ有効になっていません。
          </p>
        ) : null}

        {enabled.data?.tci ? (
          <>
            <p className="tste-muted tste-note">
              自分が参加している案件の、目的・担当・決まっていること・必読資料を、出典つきで見られます。ここでの表示は、評価や配置には使われません。
            </p>
            <Projects />
          </>
        ) : null}
      </main>
    </div>
  );
}
