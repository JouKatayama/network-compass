"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, useSyncExternalStore } from "react";

import {
  DEMO_MEMBERS,
  fetchTciBrief,
  fetchTciExplanation,
  fetchTciFeatures,
  deleteAllTciFeedback,
  deleteTciFeedback,
  fetchTciFeedback,
  fetchTciProjects,
  fetchTciRecommendations,
  fetchTciSettings,
  getTciActor,
  putTciFeedback,
  putTciSettings,
  setTciActor,
  subscribeTciIdentity,
  tciErrorText,
  type BriefBlock,
  type BriefView,
  type EvidenceRef,
  type FeedbackLabel,
  type ItemKind,
  type ReasonCode,
  type Recommendation,
} from "../../lib/api/tci";
import { AppRail } from "../shared/app-rail";
import { OnboardingPanel } from "./onboarding-panel";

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

export function useActor(): string {
  return useSyncExternalStore(subscribeTciIdentity, getTciActor, () => "");
}

export function IdentitySwitch() {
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
    <>
      {" "}
      <small className="tci-source">
        出典: {evidence.title}・版 {evidence.version}・更新 {evidence.updatedAt}
      </small>
    </>
  );
}

function Block({ block }: { block: BriefBlock }) {
  const confirmed = block.items.length > 0;
  return (
    <section
      aria-labelledby={`tci-block-${block.kind}`}
      className={`tste-card tci-block tci-block--${block.kind}`}
      data-testid="tci-block"
    >
      <div className="tci-block-head">
        <h3 id={`tci-block-${block.kind}`}>
          <span aria-hidden="true">{BLOCK_GLYPH[block.kind]}</span>{" "}
          {block.title}
        </h3>
        <span
          className={
            confirmed ? "tci-status" : "tci-status tci-status--unknown"
          }
          data-testid="tci-block-status"
        >
          {confirmed ? `出典あり ${block.items.length} 件` : "情報未確認"}
        </span>
      </div>
      {confirmed ? (
        <ul className="tste-plain-list tci-lines">
          {block.items.map((item) => (
            <li key={`${item.evidence.sourceRef}-${item.text}`}>
              {item.text}
              <Source evidence={item.evidence} />
            </li>
          ))}
        </ul>
      ) : (
        <p className="tci-unconfirmed">{block.note ?? "情報未確認"}</p>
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
      <div className="tci-brief-grid">
        {data.blocks.map((block) => (
          <Block block={block} key={block.kind} />
        ))}
      </div>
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

const FEEDBACK_LABEL: Record<FeedbackLabel, string> = {
  not_needed: "不要",
  useful: "役に立った",
  wrong_info: "誤情報",
};

const FEEDBACK_ORDER: FeedbackLabel[] = ["useful", "not_needed", "wrong_info"];

const KIND_LABEL: Record<ItemKind, string> = {
  knowledge: "資料・テンプレート",
  work: "参画時の必読資料",
};

function Card({
  item,
  given,
  saving,
  onGive,
}: {
  item: Recommendation;
  given: FeedbackLabel | undefined;
  saving: boolean;
  onGive: (label: FeedbackLabel) => void;
}) {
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
      <div
        aria-label={`「${item.title}」への反応`}
        className="tste-actions-row"
        role="group"
      >
        {FEEDBACK_ORDER.map((label) => (
          <button
            aria-pressed={given === label}
            disabled={saving}
            key={label}
            onClick={() => onGive(label)}
            type="button"
          >
            {FEEDBACK_LABEL[label]}
          </button>
        ))}
      </div>
    </li>
  );
}

function SettingsPanel({ projectId }: { projectId: string }) {
  const actor = useActor();
  const client = useQueryClient();
  const settings = useQuery({
    queryFn: ({ signal }) => fetchTciSettings(signal),
    queryKey: ["tci-settings", actor],
    staleTime: 0,
  });
  const save = useMutation({
    mutationFn: (kinds: ItemKind[]) => putTciSettings(kinds),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["tci-settings", actor] });
      await client.invalidateQueries({
        queryKey: ["tci-recommendations", actor, projectId],
      });
    },
  });
  if (settings.isError)
    return (
      <p className="tste-error" role="alert">
        {tciErrorText(settings.error, "表示の設定を読み込めませんでした。")}
      </p>
    );
  if (!settings.data) return null;
  const shown = settings.data.shownKinds;
  const toggle = (kind: ItemKind) =>
    save.mutate(
      shown.includes(kind) ? shown.filter((k) => k !== kind) : [...shown, kind],
    );
  return (
    <fieldset className="tste-fieldset" disabled={save.isPending}>
      <legend>一覧に出す種類</legend>
      {(Object.keys(KIND_LABEL) as ItemKind[]).map((kind) => (
        <label className="tste-field tste-field--inline" key={kind}>
          <input
            checked={shown.includes(kind)}
            onChange={() => toggle(kind)}
            type="checkbox"
          />{" "}
          <span>{KIND_LABEL[kind]}</span>
        </label>
      ))}
      <p className="tste-muted tste-note">
        あなたの一覧にだけ効きます。ほかの人の一覧は変わりません。通知は送りません（通知の仕組みは、まだありません）。
      </p>
      {save.isError ? (
        <p className="tste-error" role="alert">
          {tciErrorText(save.error, "保存できませんでした。")}
        </p>
      ) : null}
    </fieldset>
  );
}

function RecommendationsPanel({ projectId }: { projectId: string }) {
  const actor = useActor();
  const client = useQueryClient();
  const recs = useQuery({
    queryFn: ({ signal }) => fetchTciRecommendations(projectId, signal),
    queryKey: ["tci-recommendations", actor, projectId],
    staleTime: 0,
  });
  const feedback = useQuery({
    queryFn: ({ signal }) => fetchTciFeedback(projectId, signal),
    queryKey: ["tci-feedback", actor, projectId],
    staleTime: 0,
  });
  // A reaction of "wrong" moves the item out of the list, so the list is read again too.
  const refresh = () =>
    Promise.all([
      client.invalidateQueries({
        queryKey: ["tci-feedback", actor, projectId],
      }),
      client.invalidateQueries({
        queryKey: ["tci-recommendations", actor, projectId],
      }),
    ]);
  const give = useMutation({
    mutationFn: (v: { id: string; label: FeedbackLabel; title: string }) =>
      putTciFeedback(v.id, v.label),
    onSuccess: refresh,
  });
  const [confirming, setConfirming] = useState(false);
  const restore = useMutation({
    mutationFn: (id: string) => deleteTciFeedback(id),
    onSuccess: refresh,
  });
  const clearAll = useMutation({
    mutationFn: () => deleteAllTciFeedback(),
    onSuccess: async () => {
      setConfirming(false);
      give.reset();
      restore.reset();
      await refresh();
    },
  });
  const given = new Map(
    (feedback.data?.entries ?? []).map((e) => [e.recommendationId, e.label]),
  );
  return (
    <section aria-labelledby="tci-rec-heading">
      <h2 id="tci-rec-heading">あなたの担当に役立つ資料</h2>
      <p className="tste-muted tste-note">
        あなたの担当と、再利用が承認された資料の組み合わせだけを出します。人どうしを比べたり、並べたりはしません。見つかったことは、承認の代わりになりません。
      </p>
      <SettingsPanel projectId={projectId} />
      <p className="tste-muted tste-note">
        「役に立った」「不要」「誤情報」は、あなただけに保存します。資料についての反応で、人の評価や配置には使いません。「誤情報」を付けた資料は、あなたの一覧から隠れます。ほかの人の一覧は変わらず、下の「隠した資料」からいつでも戻せます。ほかの反応では、表示は変わりません。
      </p>
      <p className="tste-muted tste-note">
        反応は、最後に更新してから 90
        日を過ぎたものを、運用者が消します（期間は仮置きです）。自分で消すこともできます。
      </p>
      <div className="tste-actions-row">
        {confirming ? (
          <>
            <span>
              これまでの反応をすべて消します。隠した資料は、一覧に戻ります。
            </span>
            <button
              disabled={clearAll.isPending}
              onClick={() => clearAll.mutate()}
              type="button"
            >
              消す
            </button>
            <button
              disabled={clearAll.isPending}
              onClick={() => setConfirming(false)}
              type="button"
            >
              やめる
            </button>
          </>
        ) : (
          <button
            onClick={() => {
              clearAll.reset();
              setConfirming(true);
            }}
            type="button"
          >
            自分の反応をすべて消す
          </button>
        )}
      </div>
      {clearAll.isError ? (
        <p className="tste-error" role="alert">
          {tciErrorText(clearAll.error, "反応を消せませんでした。")}
        </p>
      ) : null}
      {clearAll.isSuccess && !confirming ? (
        <p className="tste-muted" role="status">
          これまでの反応を、すべて消しました。
        </p>
      ) : null}
      {give.isError ? (
        <p className="tste-error" role="alert">
          {tciErrorText(give.error, "反応を保存できませんでした。")}
        </p>
      ) : null}
      {restore.isError ? (
        <p className="tste-error" role="alert">
          {tciErrorText(restore.error, "表示に戻せませんでした。")}
        </p>
      ) : null}
      {give.isSuccess && give.variables?.label === "wrong_info" ? (
        <p className="tste-muted" role="status">
          「{give.variables.title}
          」を、あなたの一覧から隠しました。下の「隠した資料」から戻せます。
        </p>
      ) : null}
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
            <Card
              given={given.get(item.recommendationId)}
              item={item}
              key={item.recommendationId}
              onGive={(label) =>
                give.mutate({
                  id: item.recommendationId,
                  label,
                  title: item.title,
                })
              }
              saving={
                give.isPending && give.variables?.id === item.recommendationId
              }
            />
          ))}
        </ul>
      ) : null}
      {recs.data?.hasMore ? (
        <p className="tste-muted tste-note">
          ほかにも候補があります。表示は 5 件までです。
        </p>
      ) : null}
      {recs.data?.hidden?.length ? (
        <details className="tste-card">
          <summary>隠した資料（{recs.data.hidden.length} 件）</summary>
          <p className="tste-muted tste-note">
            「誤情報」と付けて、あなたの一覧から隠した資料です。ほかの人の一覧には、そのまま出ています。
          </p>
          <ul className="tste-plain-list">
            {recs.data.hidden.map((item) => (
              <li data-testid="tci-hidden" key={item.recommendationId}>
                <span className="tste-graph-kind">{item.itemLabel}</span>{" "}
                {item.title}{" "}
                <button
                  aria-label={`「${item.title}」を一覧に戻す`}
                  disabled={restore.isPending}
                  onClick={() => restore.mutate(item.recommendationId)}
                  type="button"
                >
                  一覧に戻す
                </button>
              </li>
            ))}
          </ul>
        </details>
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
      <OnboardingPanel key={`o-${actor}-${current}`} projectId={current} />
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
            <p className="tste-muted tste-note" data-testid="tci-scope-note">
              このページは、案件の経緯と資料だけを出します。人についての評価や比較は出しません。
            </p>
            <Projects />
            <p className="tste-muted tste-note">
              <a data-testid="tci-assets-link" href="/tci/assets">
                自分の案件で使える資産の一覧
              </a>
              （再利用が認められたものだけ）
            </p>
          </>
        ) : null}
      </main>
    </div>
  );
}
