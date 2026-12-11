"use client";

import {
  useMutation,
  useQuery,
  useQueryClient,
  type UseQueryResult,
} from "@tanstack/react-query";
import { useState, useSyncExternalStore, type ReactNode } from "react";

import type {
  RecommendationSchema,
  RecommendationsResponseSchema,
} from "../../lib/api/generated";
import {
  fetchInvestmentRecommendations,
  fetchRecommendations,
  postRecommendationFeedback,
} from "../../lib/api/recommendations";
import { fetchAvailableSkills } from "../../lib/api/my-skills";
import { fetchTciFeatures } from "../../lib/api/tci";
import {
  DEFAULT_LIMIT,
  MAX_LIMIT,
  MIN_LIMIT,
  readLimit,
  saveLimit,
  subscribeLimit,
} from "../../lib/recommendation-limit";
import { AppRail } from "../shared/app-rail";

type Purpose = "connect" | "work" | "growth" | "contribution";
type SetAside = "SNOOZED" | "DISMISSED" | "NOT_RELEVANT";

const PURPOSES: { id: Purpose; label: string; state: string | null }[] = [
  { id: "connect", label: "つながり", state: null },
  { id: "work", label: "仕事", state: "別の画面" },
  { id: "growth", label: "成長", state: "未実装" },
  { id: "contribution", label: "貢献", state: "未実装" },
];

// How long the API keeps a person out of the list after each answer (the API's own cooldowns).
const ANSWERS: { type: SetAside; label: string; days: number }[] = [
  { days: 60, label: "あとで", type: "SNOOZED" },
  { days: 28, label: "見送り", type: "DISMISSED" },
  { days: 90, label: "不要", type: "NOT_RELEVANT" },
];

const REASON_TAG: Record<string, string> = {
  BECOMING_DORMANT: "関係が薄れかけている",
  COMMON_ACTIVITY: "共通の活動",
  COMMON_COMMUNITY: "共通のコミュニティ",
  INVESTMENT_POTENTIAL: "公開スキルがある",
  ORG_PROXIMITY: "同じ組織",
  STRONG_PAST_RELATIONSHIP: "過去に深く関わった",
};

const SECTIONS: {
  basis: string;
  category: RecommendationSchema["category"];
  empty: string;
  title: string;
  source: "mixed" | "investment";
}[] = [
  {
    basis: "根拠: あなた自身の交流の記録",
    category: "RECONNECT",
    empty: "いま、出せる人はいません。",
    source: "mixed",
    title: "つながりを取り戻す",
  },
  {
    basis: "根拠: 共通の活動・コミュニティ・組織の公開情報",
    category: "DISCOVER",
    empty: "いま、出せる人はいません。",
    source: "mixed",
    title: "新しく出会う",
  },
  {
    basis: "根拠: 本人が公開しているスキル",
    category: "INVESTMENT",
    empty: "いま、出せる人はいません。",
    source: "investment",
    title: "関係を築き始める",
  },
];

function initials(name: string): string {
  return name
    .split(/\s+/)
    .map((w) => w[0] ?? "")
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

function PersonCard({
  busy,
  item,
  onAnswer,
}: {
  busy: boolean;
  item: RecommendationSchema;
  onAnswer: (type: SetAside) => void;
}) {
  const { person } = item;
  return (
    <li className="studio-card" data-testid="studio-card">
      <div className="studio-card-head">
        <span aria-hidden="true" className="studio-avatar">
          {initials(person.displayName) || "—"}
        </span>
        <div>
          <p className="studio-name">{person.displayName}</p>
          {person.organizationName ? (
            <p className="studio-meta">{person.organizationName}</p>
          ) : null}
        </div>
        <span className="studio-tag">
          {REASON_TAG[item.reasonCode] ?? "理由あり"}
        </span>
      </div>
      <p className="studio-reason">{item.reasonText}</p>
      {person.skillNames?.length ? (
        <ul aria-label="公開しているスキル" className="studio-skills">
          {person.skillNames.map((name) => (
            <li key={name}>{name}</li>
          ))}
        </ul>
      ) : null}
      {item.lastContactAt ? (
        <p className="studio-meta">
          最後の交流: {item.lastContactAt.slice(0, 10)}
        </p>
      ) : null}
      <div className="studio-actions">
        <a
          className="studio-link"
          href={`/people/${person.personId}`}
          aria-label={`${person.displayName}のプロフィールを見る`}
        >
          プロフィールを見る
        </a>
        {ANSWERS.map((a) => (
          <button
            aria-label={`${person.displayName}を${a.label}にする`}
            disabled={busy}
            key={a.type}
            onClick={() => onAnswer(a.type)}
            type="button"
          >
            {a.label}
          </button>
        ))}
      </div>
    </li>
  );
}

function Section({
  busyId,
  category,
  filter,
  items,
  onAnswer,
  query,
  section,
}: {
  busyId: string | null;
  category: string;
  filter: ReactNode;
  items: RecommendationSchema[];
  onAnswer: (item: RecommendationSchema, type: SetAside) => void;
  query: UseQueryResult<RecommendationsResponseSchema>;
  section: (typeof SECTIONS)[number];
}) {
  const id = `studio-${category}`;
  return (
    <section
      aria-labelledby={id}
      className="studio-section"
      data-testid="studio-section"
    >
      <h2 id={id}>{section.title}</h2>
      <p className="studio-meta">{section.basis}</p>
      {filter}
      {query.isLoading ? (
        <p className="studio-meta" role="status">
          読み込み中…
        </p>
      ) : null}
      {query.isError ? (
        <p className="studio-error" role="alert">
          読み込めませんでした。{" "}
          <button onClick={() => void query.refetch()} type="button">
            再試行
          </button>
        </p>
      ) : null}
      {query.data && !items.length ? (
        <p className="studio-meta">{section.empty}</p>
      ) : null}
      {items.length ? (
        <ul className="studio-list">
          {items.map((item) => (
            <PersonCard
              busy={busyId === item.person.personId}
              item={item}
              key={item.person.personId}
              onAnswer={(type) => onAnswer(item, type)}
            />
          ))}
        </ul>
      ) : null}
    </section>
  );
}

function ConnectPanel({ limit }: { limit: number }) {
  const client = useQueryClient();
  // Narrows the third section to one public skill. Kept nowhere: it is gone on reload.
  const [skill, setSkill] = useState("");
  const skills = useQuery({
    queryFn: ({ signal }) => fetchAvailableSkills(signal),
    queryKey: ["available-skills"],
    staleTime: 10 * 60 * 1000,
  });
  const mixed = useQuery({
    queryFn: ({ signal }) => fetchRecommendations(signal, limit),
    queryKey: ["studio-recommendations", limit],
    staleTime: 0,
  });
  const investment = useQuery({
    queryFn: ({ signal }) =>
      fetchInvestmentRecommendations(signal, limit, skill || undefined),
    queryKey: ["studio-investment", limit, skill],
    staleTime: 0,
  });
  const answer = useMutation({
    mutationFn: ({
      item,
      type,
    }: {
      item: RecommendationSchema;
      type: SetAside;
    }) =>
      postRecommendationFeedback({
        category: item.category,
        clientRequestId: crypto.randomUUID(),
        feedbackType: type,
        reasonCode: item.reasonCode,
        subjectPersonId: item.person.personId,
      }),
    onSuccess: async () => {
      await Promise.all([
        client.invalidateQueries({ queryKey: ["studio-recommendations"] }),
        client.invalidateQueries({ queryKey: ["studio-investment"] }),
        client.invalidateQueries({ queryKey: ["recommendations"] }),
      ]);
    },
  });
  const done = answer.isSuccess ? answer.variables : null;
  const days = ANSWERS.find((a) => a.type === done?.type)?.days;
  return (
    <>
      {done ? (
        <p className="studio-notice" role="status">
          {done.item.person.displayName}さんを、一覧から外しました。{days}{" "}
          日間は、この一覧に出ません。
        </p>
      ) : null}
      {answer.isError ? (
        <p className="studio-error" role="alert">
          保存できませんでした。
        </p>
      ) : null}
      {SECTIONS.map((section) => {
        const query = section.source === "mixed" ? mixed : investment;
        return (
          <Section
            filter={
              section.source === "investment" ? (
                <label className="studio-limit">
                  <span>公開スキルで絞る</span>
                  <select
                    onChange={(e) => setSkill(e.target.value)}
                    value={skill}
                  >
                    <option value="">すべて</option>
                    {(skills.data?.skills ?? []).map((s) => (
                      <option key={s.skillId} value={s.name}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                </label>
              ) : null
            }
            busyId={
              answer.isPending ? answer.variables.item.person.personId : null
            }
            category={section.category}
            items={(query.data?.items ?? []).filter(
              (i) => i.category === section.category,
            )}
            key={section.category}
            onAnswer={(item, type) => answer.mutate({ item, type })}
            query={query}
            section={section}
          />
        );
      })}
    </>
  );
}

function OtherPurpose({ purpose }: { purpose: Exclude<Purpose, "connect"> }) {
  const tci = useQuery({
    queryFn: ({ signal }) => fetchTciFeatures(signal),
    queryKey: ["tci-features"],
    staleTime: Infinity,
  });
  if (purpose === "work")
    return (
      <section className="studio-section" data-testid="studio-other">
        <h2>仕事</h2>
        <p>
          仕事のための資料は、案件の文脈（出典つき）から出します。人の推薦とは別の画面で、混ぜません。
        </p>
        {tci.data?.tci ? (
          <a className="studio-link" href="/tci">
            チーム・案件を開く
          </a>
        ) : (
          <p className="studio-meta">この環境では、有効になっていません。</p>
        )}
      </section>
    );
  return (
    <section className="studio-section" data-testid="studio-other">
      <h2>{purpose === "growth" ? "成長" : "貢献"}</h2>
      <p>
        この目的の推薦は、まだ作っていません（未実装）。出ていないのは、該当する人がいないからではありません。
      </p>
    </section>
  );
}

export function RecommendationStudio() {
  const [purpose, setPurpose] = useState<Purpose>("connect");
  const limit = useSyncExternalStore(
    subscribeLimit,
    readLimit,
    () => DEFAULT_LIMIT,
  );
  return (
    <div className="app-shell">
      <AppRail />
      <main className="studio-page">
        <header className="studio-header">
          <p className="page-kicker">RECOMMENDATIONS · おすすめ</p>
          <h1>おすすめ</h1>
          <p className="studio-intro">
            理由と根拠をつけて、種類ごとに分けて出します。人の点数や順位は付けず、人と資料を混ぜた一覧も作りません。外したい人は、いつでも外せます。
          </p>
        </header>

        <div aria-label="目的" className="studio-purposes" role="group">
          {PURPOSES.map((p) => (
            <button
              aria-pressed={purpose === p.id}
              className="studio-purpose"
              key={p.id}
              onClick={() => setPurpose(p.id)}
              type="button"
            >
              {p.label}
              {p.state ? (
                <span className="studio-purpose-state">（{p.state}）</span>
              ) : null}
            </button>
          ))}
        </div>

        {purpose === "connect" ? (
          <>
            <label className="studio-limit">
              <span>表示件数（種類ごと）</span>
              <select
                onChange={(e) => saveLimit(Number(e.target.value))}
                value={limit}
              >
                {Array.from(
                  { length: MAX_LIMIT - MIN_LIMIT + 1 },
                  (_, i) => MIN_LIMIT + i,
                ).map((n) => (
                  <option key={n} value={n}>
                    {n} 件
                  </option>
                ))}
              </select>
            </label>
            <p className="studio-meta">
              この設定は、このブラウザにだけ保存します。サーバーには送りません。「つながりを取り戻す」「新しく出会う」の並びは、決まった規則による表示順です（内部の値は出しません）。「関係を築き始める」の並びは、公開スキルの数や役職と関係なく、週ごとに入れ替わります。どれも、人の優劣を示すものではありません。
            </p>
            <ConnectPanel limit={limit} />
          </>
        ) : (
          <OtherPurpose purpose={purpose} />
        )}
      </main>
    </div>
  );
}
